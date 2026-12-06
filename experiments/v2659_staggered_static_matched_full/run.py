"""Drive the common static route with three native policies and one supervisor."""
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

from dispatch import APPROACH, ARMS, EXP, HERE, OUT, ROOT, load

PAIR = EXP / "v2645_staggered_matched_reverse_physical"
QUALIFIER = EXP / "v2644_staggered_signed_native_entry"
MOTION_LIMIT, DECISIONS, STOP = 24000, 180, 2200
LENGTHS = (320, 160, 80, 40, 20, 5)


def prefix_worker():
    original = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(PAIR / "dispatch.py")
        return load(PAIR / "run.py", "v2659_paired_prefix")
    finally:
        sys.modules["dispatch"] = original


def configure(runner, worker, arm):
    runner.HERE, runner.OUT, runner.SCREEN, runner.METHOD = HERE, OUT, APPROACH, ARMS[arm]
    base_prefix = runner.execute

    def execute(vehicle, setup, modules, log, audit=None):
        import policy

        outcome = base_prefix(vehicle, setup, modules, log, audit)
        assert vehicle.count == 3410 and outcome["termination"] == "schedule_complete"
        worker.check_prefix(vehicle, log)
        driver, _, fixed, _ = modules
        task = runner.read(runner.NATIVE / "staggered_partition/TASK.json")
        signed = np.asarray(task["signed_path"])
        reverse = int(np.flatnonzero(signed[:, 3] == -1)[0]) - 1
        forward = reverse + int(np.flatnonzero(signed[reverse + 1:, 3] == 1)[0])
        legs = ((-1, reverse, forward), (1, forward, len(signed) - 1))
        public = runner.worker.public_setup(setup)
        field = policy.Gate(public).footprint
        stop = np.zeros((STOP, 2))
        replies = log.parent / "NATIVE_DECISIONS.jsonl"
        if audit is None:
            native = worker.import_scoped(EXP / "v2469_dynamic_native_proposal_binding", "run.py", "v2659_controller_view")
            qualified = worker.import_scoped(QUALIFIER, "run.py", "v2659_frozen_native_methods")
            manifest = runner.read(OUT / "SOURCE_READBACK.json")["files"]

        def certify(move, gear):
            origin = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
            initial = fixed.rpccr_pose.initial(origin)
            initial["state"][4] = origin["lateral_m_s"]
            predictor = runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)
            proof, states = runner.certify(predictor, np.vstack((move, stop)), gear, field, policy, public)
            return vehicle.count, states, proof

        def advance(commands, authority):
            count = vehicle.count
            assert authority[2]["admitted"] and authority[0] <= count
            assert count + len(commands) <= authority[0] + len(authority[1]) - 1
            if audit is not None:
                audit(count, count + len(commands), authority)
            runner.committed.advance(vehicle, commands)

        def stop_with(authority, gear, motion, emit):
            start = vehicle.count
            assert authority[0] + len(authority[1]) - 1 == start + STOP
            advance(stop, authority)
            outcome["executed_gears"].append({"gear": gear, "motion_native": motion, "stop_native": STOP})
            outcome["motion_native"] += motion
            emit({"kind": "stop", "native": start, "gear": gear, "duration": STOP})

        def at_cusp(pose, end, distance, heading):
            x, y, yaw = pose[:3]
            rear = (x - .3 * math.cos(yaw), y - .3 * math.sin(yaw))
            return (math.dist(rear, signed[end, :2]) <= distance
                    and abs(math.remainder(yaw - signed[end, 2], math.tau)) <= heading)

        def actual_is_stopped():
            return (np.linalg.norm(vehicle.d.qvel[:2]) <= .003 and abs(vehicle.d.qvel[5]) <= .003
                    and np.max(abs(vehicle.adapter.last[2:])) <= 1e-10)

        def native_reply(route, attempt, raw_stream):
            packet = vehicle.sensor_rows[-1]
            scan = {name: packet[name] for name in ("native_tick", "time", "xy", "yaw", "ranges")}
            measured = {"body": list(vehicle.body()), "scan": scan, "path": route["path"], "leg": route["leg"]}
            digest = hashlib.sha256(json.dumps(measured, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            metadata = {"native": vehicle.count, "attempt": attempt, "input_sha256": digest}
            if audit is not None:
                row = json.loads(raw_stream.readline())
                assert all(row[name] == value for name, value in metadata.items())
                return row["reply"]

            view = native.ControllerView(vehicle, packet, log.parent / "vehicle")
            began = time.monotonic()
            try:
                if arm == "rpp":
                    answer = qualified.rpp(driver, view, route, manifest, log.parent)
                elif arm == "dwa-signed":
                    answer = qualified.dwa(driver, view, route, manifest, True)
                else:
                    answer = qualified.mppi(driver, view, route, manifest, log.parent)
            except RuntimeError as error:
                answer = {"status": None, "command": None, "error": str(error)}
            raw_stream.write(json.dumps({**metadata, "elapsed_s": time.monotonic() - began, "reply": answer},
                                        separators=(",", ":"), allow_nan=False) + "\n")
            return answer

        with log.open("a", buffering=1) as signed_stream, replies.open("r" if audit is not None else "x") as raw_stream:
            def emit(row):
                signed_stream.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")

            def stop_reason(termination, classification):
                outcome.update(termination=termination, classification=classification)

            for gear, start, end in legs:
                if not actual_is_stopped():
                    stop_reason("gear_interlock_refused", "safety_refusal")
                    break
                held = certify(np.empty((0, 2)), gear)
                if not held[2]["admitted"]:
                    stop_reason("initial_brake_refused", "safety_refusal")
                    break
                cursor, moved = start, 0
                planned_stop = False
                for _ in range(DECISIONS):
                    available = MOTION_LIMIT - (outcome["motion_native"] - 1210) - moved
                    if available < min(LENGTHS):
                        stop_reason("motion_budget", "other_nonarrival")
                        break
                    x, y, yaw = vehicle.body()[:3]
                    rear = np.array([x - .3 * math.cos(yaw), y - .3 * math.sin(yaw)])
                    window = signed[cursor:min(cursor + 21, end + 1), :2]
                    cursor = min(cursor + int(np.argmin(np.linalg.norm(window - rear, axis=1))), end - 1)
                    route = {**task, "path": signed[cursor:, :3].tolist(), "leg": signed[cursor:end + 1, :3].tolist()}
                    selected, usable, finite, any_safe = None, False, False, False
                    for attempt in range(12 if arm == "mppi" else 1):
                        response = native_reply(route, attempt, raw_stream)
                        pair = response.get("command")
                        if response.get("status") != 0 or not pair or not all(map(math.isfinite, pair)):
                            continue
                        finite = True
                        speed, yaw_rate = pair
                        if not (gear * speed >= .005 and abs(speed) <= .10000001 and abs(yaw_rate) <= abs(speed) / 1.32 + 1e-8):
                            continue
                        usable = True
                        speed = math.copysign(min(.1, abs(speed)), speed)
                        yaw_rate = float(np.clip(yaw_rate, -abs(speed) / 1.32, abs(speed) / 1.32))
                        direction = np.array([math.cos(yaw), math.sin(yaw)])
                        for length in LENGTHS:
                            if length > available:
                                continue
                            request = np.broadcast_to([speed, yaw_rate], (length, 2))
                            authority = certify(request, gear)
                            any_safe |= authority[2]["admitted"]
                            end_pose = authority[1][-1]
                            signed_progress = gear * ((end_pose[:2] - authority[1][0, :2]) @ direction)
                            planned_stop = (at_cusp(end_pose, end, .07, .12) if gear < 0 else
                                            math.dist(end_pose[:2], task["goal_xy"]) <= .34)
                            if authority[2]["admitted"] and (signed_progress >= .001 or planned_stop):
                                selected = request, authority, planned_stop
                                break
                        if selected is not None:
                            break
                    if selected is None:
                        if usable and not any_safe:
                            stop_reason("no_certified_motion", "safety_refusal")
                        elif finite:
                            stop_reason("no_signed_native_progress", "other_nonarrival")
                        else:
                            stop_reason("no_finite_native_reply", "technical_censor")
                        break
                    request, held, planned_stop = selected
                    emit({"kind": "native_motion", "native": vehicle.count, "gear": gear, "route_cursor": cursor,
                          "request": request[0].tolist(), "duration": len(request), "proof": held[2]})
                    advance(request, held)
                    moved += len(request)
                    if planned_stop:
                        break
                else:
                    stop_reason("gear_decision_budget", "other_nonarrival")
                stop_with(held, gear, moved, emit)
                if outcome["termination"] != "schedule_complete":
                    break
                if gear < 0 and not at_cusp(vehicle.body(), end, .10, .15):
                    stop_reason("stopped_outside_cusp_pose", "other_nonarrival")
                    break
            distance, heading = runner.pose(vehicle, task["goal_xy"], task["goal_yaw"])
            if outcome["termination"] == "schedule_complete" and distance <= .45 and heading > .15:
                turn = math.remainder(task["goal_yaw"] - vehicle.body()[2], math.tau)
                corrections = []
                if actual_is_stopped():
                    for speed in (.04, -.04, .06):
                        gear = 1 if speed > 0 else -1
                        hold = certify(np.empty((0, 2)), gear)
                        if not hold[2]["admitted"]:
                            continue
                        for length in (160, 320, 480, 640):
                            request = np.broadcast_to([speed, math.copysign(abs(speed) / 1.32, turn)], (length, 2))
                            authority = certify(request, gear)
                            pose = authority[1][-1]
                            error = abs(math.remainder(pose[2] - task["goal_yaw"], math.tau))
                            if (authority[2]["admitted"] and math.dist(pose[:2], task["goal_xy"]) <= .34 and error <= .10
                                and outcome["motion_native"] - 1210 + length <= MOTION_LIMIT):
                                corrections.append((length, error, gear, request, authority))
                if corrections:
                    length, _, gear, request, authority = min(corrections, key=lambda row: row[:2])
                    emit({"kind": "shared_terminal_correction", "native": vehicle.count, "request": request[0].tolist(),
                          "duration": length, "proof": authority[2]})
                    advance(request, authority)
                    stop_with(authority, gear, length, emit)
                else:
                    stop_reason("no_qualified_terminal_correction", "other_nonarrival")
            if audit is not None:
                assert not raw_stream.read()
            outcome["physical_steps"] = vehicle.count
            emit({"kind": "terminal", **outcome})
        return outcome

    runner.execute = execute


def main():
    arm, mode = sys.argv[1:]
    assert arm in ARMS and mode == "capture" and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        worker = prefix_worker()
        runner = worker.import_scoped(worker.PARENT, "run.py", "v2659_frozen_reference")
        configure(runner, worker, arm)
        modules = runner.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        drive = OUT / arm / "drive"
        drive.mkdir(parents=True)
        runner.capture(drive, modules)


if __name__ == "__main__":
    main()
