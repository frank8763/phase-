"""Execute the frozen tracking requests through fresh physical certificates."""
import hashlib
import json
import os
import subprocess
import sys

import numpy as np

from dispatch import BLOCK, CAP, EXP, GEOMETRY, HERE, METHOD, OUT, PRIOR_END, ROOT, ROOT_DRIVE, SCREEN, STOP, load


common = load(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py")
worker = common.bind_worker()
committed = worker.committed
read = worker.read
SCAN_STRIDE = 5


def reproduce(vehicle, commands):
    scan = committed.reference.scan
    for command in commands:
        if vehicle.count % SCAN_STRIDE == 0:
            scan(vehicle)
        vehicle.step(command[1], command[2], command[5])
    scan(vehicle)


def execute(vehicle, setup, modules, decision_log, authority=None):
    _, dense, fixed, _ = modules
    assert vehicle.count == PRIOR_END
    selected_record = read(SCREEN / "drive/RESULT.json")
    expected = selected_record["selected"]
    requests = np.asarray(read(SCREEN / "drive/SELECTED_REQUESTS.json"))
    normal = expected["motion_native"]
    assert requests.shape == (normal + STOP, 2) and np.all(requests[-STOP:] == 0.)
    assert normal <= CAP and committed.digest(requests) == expected["requests_sha256"]
    public = worker.public_setup(setup)

    import policy

    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    gate, field = fixed.ProductionGate(public), policy.Gate(public).footprint
    shared = committed.shared
    seen = 0
    observations = []

    def forecast(steps):
        nonlocal seen
        for packet in vehicle.sensor_rows[seen:]:
            actor.observe({name: packet[name] for name in ("native_tick", "time", "xy", "yaw", "ranges")})
            state = actor.axis_gate.estimate
            if state is not None and packet["native_tick"] % 50 == 0:
                cells = np.asarray(state["outer_state_cells"])
                observations.append((packet["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
        seen = len(vehicle.sensor_rows)
        time = vehicle.sensor_rows[-1]["time"]
        ages = np.arange(steps + 1) * shared.DT
        return time, shared.hull(actor, observations, time, ages, worker.periodic, policy.union_belief)["periodic_history"]

    def hold_at(root, bounds):
        return committed.zero_proof(gate, policy, field, root, (bounds[0][:STOP + 1], bounds[1][:STOP + 1]))

    def verify_motion(root, bounds, proposed):
        n = len(proposed) + 1
        proof, span, _ = committed.sequence_proof(
            fixed, worker.exact, public, policy, field, root, (bounds[0][:n], bounds[1][:n]), proposed)
        return proof, span

    def execute_span(end, span, commands):
        assert vehicle.count + len(commands) == end
        if authority is not None:
            authority(vehicle.count, end, span)
        committed.advance(vehicle, commands)

    time, bounds = forecast(CAP + STOP)
    assert bounds is not None
    root = fixed.live_origin(vehicle, time)
    standstill, retained = hold_at(root, bounds)
    assert standstill == selected_record["standalone_brake"] and standstill["admitted"]
    planned, _ = verify_motion(root, bounds, requests)
    matched = planned == expected["proof"] and planned["admitted"]
    moved = 0
    completed = 0
    reason = "schedule_complete" if matched else "whole_plan_mismatch"
    status = "other_nonarrival" if matched else "technical_censor"
    with decision_log.open("x", buffering=1) as stream:
        def emit(row):
            stream.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")

        emit({"kind": "plan", "native": vehicle.count, "admitted_brake": standstill,
              "whole_plan": planned, "matches_screen": matched})
        while matched and moved < normal:
            start = vehicle.count
            count = min(BLOCK, normal - moved)
            try:
                time, bounds = forecast(count + STOP)
            except (AssertionError, ValueError, RuntimeError) as error:
                reason, status = f"causal_history_{type(error).__name__}", "technical_censor"
                break
            if bounds is None:
                reason, status = "causal_envelope_unavailable", "technical_censor"
                break
            root = fixed.live_origin(vehicle, time)
            hold, fallback = hold_at(root, bounds)
            if not hold["admitted"]:
                emit({"kind": "hold_refused", "native": start, "proof": hold})
                reason, status = "standalone_brake_refused", "safety_refusal"
                break
            retained = fallback
            proposed = np.vstack((requests[moved:moved + count], requests[-STOP:]))
            proof, span = verify_motion(root, bounds, proposed)
            emit({"kind": "block", "native": start, "duration": count, "standalone": hold, "motion_and_brake": proof})
            if not proof["admitted"]:
                reason, status = "block_motion_refused", "safety_refusal"
                break
            execute_span(start + count, span, proposed[:count])
            retained = span
            moved += count
            completed += 1
        stop_start = vehicle.count
        assert retained[0] + len(retained[1]) - 1 == stop_start + STOP
        execute_span(stop_start + STOP, retained, requests[-STOP:])
        result = {"classification": status, "termination": reason, "motion_native": moved,
                  "scheduled_native": normal, "completed_blocks": completed, "stop_native": STOP}
        emit({"kind": "terminal", **result})
    return result


def capture(drive, modules):
    driver = modules[0]
    refuge = worker.prefix.refuge_for("west")
    folder = ROOT_DRIVE / "vehicle"
    setup = read(folder / "SETUP.json")
    entry = common.physical.PRIOR / common.physical.scope_for("west")
    task, known = (read(entry / name) for name in ("TASK.json", "PUBLIC_MAP.json"))
    target = read(GEOMETRY / "drive/RESULT.json")["forward_search"]["task"]
    assert task["goal_xy"] == target["goal_xy"] and task["goal_yaw"] == target["goal_yaw"]
    scene = load(EXP / "v2522_heldout_dynamic_zero_admission/run.py")
    commands = read(folder / "BODY_COMMANDS.json")
    assert len(commands) == PRIOR_END
    vehicle = None
    stats = None
    try:
        vehicle, _ = scene.make_vehicle(driver, drive, task, known)
        assert read(vehicle.out / "SETUP.json") == setup
        with np.load(folder / "INITIAL_STATE.npz", allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial, initial["state"])
        reproduce(vehicle, commands)
        refuge.match_prefix(vehicle, folder, PRIOR_END)
        assert [row[1:] for row in vehicle.commands] == [row[1:] for row in commands]
        outcome = execute(vehicle, setup, modules, drive / "TRACKING_BLOCKS.jsonl")
        stats = vehicle.finish()
        steps = PRIOR_END + outcome["motion_native"] + STOP
        assert steps == stats["fully_recorded_native"] == stats["root_guard_native_count"]

        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == steps
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True})
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": METHOD, "actual_native": steps, "recorded_native": steps, "stop_native": STOP,
            "normal_native": steps - STOP, "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "solver_calls": 0,
            "live_sensor_packets": len(vehicle.sensor_rows)})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), METHOD], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive)], check=True)

        distance, heading = refuge.reference.distance(vehicle, task)
        speed = stats["final_translation_speed_m_s"]
        arrived = distance <= .45 and heading <= .15 and speed <= .03
        if arrived and outcome["classification"] != "technical_censor":
            outcome["classification"] = "strict_arrival"
        driver.pilot.write(drive / "RESULT.json", {
            **outcome, "passed": True, "physical_steps": steps, "matched_prefix_native": PRIOR_END,
            "terminal_distance_m": distance, "terminal_heading_error_rad": heading, "terminal_speed_m_s": speed,
            "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"], "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "new_formal_assignments": 0})
    except Exception as error:
        if vehicle is not None and stats is None:
            vehicle.finish()
        driver.pilot.write(drive / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                           "physical_steps": None if vehicle is None else vehicle.count})
        raise


def main():
    assert sys.argv[1:] == ["shared", "capture"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for path, sha in read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        modules = committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        drive = OUT / "drive"
        drive.mkdir()
        capture(drive, modules)


if __name__ == "__main__":
    main()
