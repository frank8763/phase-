"""Run paired north continuations under the same motion and stop contract."""
import gzip
import hashlib
import json
import math
import os
import subprocess
import sys

import numpy as np

from dispatch import ANCHORS, ARMS, EXP, HERE, OUT, ROOT, ROOT_TICKS, STRIP, ZERO, load


STOP, DECISIONS, MOTION_CAP = 2200, 24, 24000
WAIT, WAIT_LIMIT = 500, 4
PUBLIC_KEYS = ("known", "actuator_ids", "limits", "slew_per_second", "dt")


def scoped(folder, file, name):
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(folder / "dispatch.py", name + "_inputs")
        return load(folder / file, name)
    finally:
        sys.modules["dispatch"] = previous


def modules():
    static = scoped(EXP / "v2678_prospective_static_four_methods", "static_policy.py", "north_static_frontends")
    policy = scoped(EXP / "v2671_vertical_equal_long_four_methods", "block_policy.py", "north_shorter_policy")
    policy.DURATIONS = (2100, 1600, 800, 400, 160, 80, 5)
    capture = policy.capture_policy()
    runner = static.frozen_reference("run.py", "north_common_brake")
    environment = runner.committed.reference.modules()
    environment[2].OUT = ROOT / "runs/v2326_global_static_bound_allocator"
    runner.committed.shared.PUBLIC_LOW = np.asarray([-5., STRIP[0]])
    runner.committed.shared.PUBLIC_HIGH = np.asarray([5., STRIP[1]])
    return static, capture, runner.worker, environment


def packets(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def tape(scope):
    vehicle = scope / "vehicle"
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as recorded, np.load(
        vehicle / "INITIAL_STATE.npz", allow_pickle=False,
    ) as initial:
        trace, state = dict(recorded), initial["state"]
    commands = json.loads((vehicle / "BODY_COMMANDS.json").read_bytes())
    return trace, state, packets(vehicle / "SENSORS.json.gz"), commands, packets(vehicle / "CONTACTS.json.gz")


def reproduce(vehicle, anchor, ticks, reference):
    trace, state, scans, commands, contacts = tape(anchor)
    assert len(commands) == ticks and np.array_equal(vehicle.initial, state)
    assert all(row[1:3] == [0., 0.] and row[5] is False for row in commands[-STOP:])
    for speed, yaw, stale in ((row[1], row[2], row[5]) for row in commands):
        if vehicle.count % 5 == 0:
            reference.scan(vehicle)
        vehicle.step(speed, yaw, stale)
    reference.scan(vehicle)
    assert vehicle.count == ticks
    assert vehicle.sensor_rows == scans and json.loads(json.dumps(vehicle.contacts)) == contacts
    assert [row[1:] for row in vehicle.commands] == [row[1:] for row in commands]
    for name in ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat", "time"):
        assert np.array_equal(np.asarray([row[name] for row in vehicle.rows]), trace[name]), name


def public_task(path):
    task = json.loads(path.read_bytes())
    return {name: task[name] for name in ("signed_path", "goal_xy", "goal_yaw")}


def stopped(vehicle):
    return (np.linalg.norm(vehicle.d.qvel[:2]) <= .003
            and abs(vehicle.d.qvel[5]) <= .003 and np.max(abs(vehicle.adapter.last[2:])) <= 1e-10)


def execute(vehicle, setup, task, environment, worker, capture, method, output, query, audit=None):
    import policy

    _, dense, fixed, _ = environment
    public = {key: setup[key] for key in PUBLIC_KEYS}
    committed = worker.committed
    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    gate, field = fixed.ProductionGate(public), policy.Gate(public).footprint
    signed = np.asarray(task["signed_path"])
    assert np.all(signed[:, 3] == 1.)
    path = signed[:, :3]
    brake = np.zeros((STOP, 2))
    ages = np.arange(capture.DURATIONS[0] + STOP + 1) * committed.shared.DT
    ablated = method == "RP-CCR-AXIS"
    proposal_method = "RP-CCR" if ablated else method
    seen = cursor = moved = waits = 0
    observations = []
    retained = None
    status, reason = "other_nonarrival", "decision_budget"
    assert stopped(vehicle)

    def apply(commands, authority):
        if audit is not None:
            audit(vehicle.count, vehicle.count + len(commands), authority)
        committed.advance(vehicle, commands)

    with output.open("x", buffering=1) as stream:
        for decision in range(DECISIONS):
            packet = vehicle.sensor_rows[-1]
            start = vehicle.count
            assert packet["native_tick"] == start
            try:
                for sample in vehicle.sensor_rows[seen:]:
                    actor.observe({key: sample[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")})
                    state = actor.axis_gate.estimate
                    if state is not None and sample["native_tick"] % 50 == 0:
                        cells = np.asarray(state["outer_state_cells"])
                        observations.append((sample["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
                seen = len(vehicle.sensor_rows)
                boxes = committed.shared.hull(actor, observations, packet["time"], ages, worker.periodic,
                                              policy.union_belief)
                modes = ("axis_cells", "public_strip") if ablated else ("periodic_history", "axis_cells", "public_strip")
                mode = next(label for label in modes if boxes[label] is not None)
                bounds = boxes[mode]
                root = fixed.live_origin(vehicle, packet["time"])
                hold, fallback = committed.zero_proof(gate, policy, field, root, tuple(a[:STOP + 1] for a in bounds))
            except (AssertionError, RuntimeError, ValueError) as error:
                capture.write(stream, {"kind": "proof_error", "native": start,
                                       "error": f"{type(error).__name__}: {error}"})
                status, reason = "technical_censor", "root_authority_error"
                break
            capture.write(stream, {"kind": "hold", "native": start, "forecast": mode, "proof": hold})
            if not hold["admitted"]:
                status, reason = "safety_refusal", "standalone_brake_refused"
                break
            retained = fallback
            if capture.pose_reached(fallback[1][-1], task):
                reason = "predicted_goal_brake"
                break
            if moved >= MOTION_CAP:
                reason = "motion_budget"
                break
            x, y, yaw, *_ = vehicle.body()
            rear = [x - .3 * math.cos(yaw), y - .3 * math.sin(yaw)]
            cursor += int(np.argmin(np.linalg.norm(path[cursor:, :2] - rear, axis=1)))
            cursor = min(cursor, len(path) - 2)
            leg = path[cursor:].tolist()
            route = {"goal_xy": task["goal_xy"], "goal_yaw": task["goal_yaw"],
                     "path": leg, "leg": leg, "cursor": cursor}
            selected, classification, cause = capture.select(
                query, proposal_method, vehicle, route, packet, root, bounds, worker,
                fixed, policy, field, public, MOTION_CAP - moved, stream,
            )
            if selected is None:
                if classification != "technical_censor" and not moved and stopped(vehicle) and waits < WAIT_LIMIT:
                    capture.write(stream, {"kind": "causal_wait", "native": start,
                                           "duration": WAIT, "trigger": cause})
                    apply(brake[:WAIT], retained)
                    waits += 1
                    continue
                status, reason = classification, cause
                break
            evidence, retained, commands = selected
            capture.write(stream, {"kind": "motion", "native": start, "route_index": cursor, **evidence})
            apply(commands, retained)
            moved += len(commands)
            if evidence["predicted_goal"]:
                reason = "predicted_goal_after_motion"
                break

        if retained is not None:
            end = retained[0] + len(retained[1]) - 1
            remaining = end - vehicle.count
            assert 0 < remaining <= STOP
            apply(brake[:remaining], retained)
            assert vehicle.count == end
        else:
            assert not moved and not waits and stopped(vehicle)
        result = {"classification": status, "termination": reason, "movement_native": moved,
                  "causal_wait_blocks": waits, "stop_native": STOP, "physical_steps": vehicle.count}
        capture.write(stream, {"kind": "terminal", **result})
    return result


def main():
    label, stage = sys.argv[1:]
    phase, method = ARMS[label]
    assert stage == "capture" and os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        drive = OUT / label / "drive"
        drive.mkdir(parents=True)
        vehicle, stats = None, None
        try:
            proof = base.read(OUT / "SOURCE_READBACK.json")
            manifest = proof["files"]
            for name, sha in manifest.items():
                assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
            static, capture, worker, environment = modules()
            driver = environment[0]
            scene = load(EXP / ZERO.name / "scene.py", "phase_north_paired_scene")
            anchor = ANCHORS[phase]
            setup = base.read(anchor / "vehicle/SETUP.json")
            task_path = ZERO / phase / "TASK.json"
            task, known = base.read(task_path), base.read(ZERO / phase / "PUBLIC_MAP.json")
            vehicle, _ = scene.make_vehicle(driver, drive, task, known)
            assert base.read(vehicle.out / "SETUP.json") == setup
            reproduce(vehicle, anchor, ROOT_TICKS[phase], worker.committed.reference)
            public = {key: setup[key] for key in PUBLIC_KEYS}
            native = "RP-CCR" if method == "RP-CCR-AXIS" else method
            solve = static.live_query(driver, environment[2], native, public, manifest, drive / "SOLVER")
            calls = 0
            with (drive / "NATIVE_REPLIES.jsonl").open("x", buffering=1) as stream:
                def query(plant, packet, route, attempt):
                    nonlocal calls
                    response = solve(plant, packet, route)
                    calls += 1
                    capture.write(stream, {"native": plant.count, "attempt": attempt, "route_index": route["cursor"],
                                           "observation_sha256": capture.identity(packet), "response": response})
                    return response

                outcome = execute(vehicle, setup, public_task(task_path), environment, worker, capture, method,
                                  drive / "DECISIONS.jsonl", query)
            stats = vehicle.finish()
            count = outcome["physical_steps"]
            assert count == stats["fully_recorded_native"] == stats["root_guard_native_count"] and stats["bad_contacts"] == 0
            from qualify_capability import replay_capability

            replay = replay_capability(vehicle)
            assert replay["passed"] and replay["replay_native"] == count
            assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
            method_id = f"NORTH-PAIRED-{phase.upper()}-{method}"
            driver.pilot.write(drive / "REPLAY.json", replay)
            driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "commit": proof["commit"]})
            driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
                "method": method_id, "actual_native": count, "recorded_native": count, "stop_native": STOP,
                "normal_native": count - STOP, "bad_contacts": stats["bad_contacts"], "solver_calls": calls,
                "live_sensor_packets": len(vehicle.sensor_rows), "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            })
            subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method_id], check=True)
            subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), phase, method], check=True)
            distance, heading = worker.committed.reference.distance(vehicle, task)
            speed = stats["final_translation_speed_m_s"]
            assert speed <= .03
            if distance <= .45 and heading <= .15 and outcome["classification"] != "technical_censor":
                outcome["classification"] = "strict_arrival"
            driver.pilot.write(drive / "RESULT.json", {
                **outcome, "phase": phase, "method": method, "passed": True, "matched_prefix_native": ROOT_TICKS[phase],
                "terminal_distance_m": distance, "terminal_heading_error_rad": heading, "terminal_speed_m_s": speed,
                "minimum_clearance_m": stats["minimum_actual_clearance_m"], "bad_contacts": 0,
                "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"], "solver_calls": calls,
            })
        except Exception as error:
            base.record.save(drive / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "physical_steps": None if vehicle is None else vehicle.count,
            }))
            if vehicle is not None and stats is None:
                vehicle.finish()
            raise


if __name__ == "__main__":
    main()
