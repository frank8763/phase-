"""Execute the frozen signed schedule under fresh static motion-and-brake checks."""
import gzip
import hashlib
import json
import math
import os
import subprocess
import sys

import numpy as np

from dispatch import BLOCK, CAP, EXP, HERE, METHOD, NATIVE, OUT, ROOT, SCOPE, SCREEN, STOP, load


common = load(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py")
worker = common.bind_worker()
committed, read = worker.committed, worker.read


def pose(vehicle, goal, yaw):
    body = vehicle.body()
    return math.dist(body[:2], goal), abs(math.remainder(body[2] - yaw, math.tau))


def certify(predictor, requests, gear, field, policy, public):
    previous = predictor.adapter.last.copy()
    states, controls = [predictor.state.copy()], []
    for pair in requests:
        state, control = predictor.step(*pair)
        states.append(state)
        controls.append(control)
    states, controls = map(np.asarray, (states, controls))
    static = float(policy.pose_values(field, states[:, :3]).min() - committed.shared.GEOMETRY_PADDING)
    legal = committed.control.legal_state(states, controls, previous, public)
    sign = bool(np.min(gear * controls[:, 2:]) >= -1e-10)
    stopped = bool(np.max(abs(controls[-1, 2:])) <= 1e-10 and np.linalg.norm(states[-1, 3:5]) <= .003
                   and abs(states[-1, 5]) <= .003)
    return {"static_lower_m": static, "legal": legal, "gear_sign_valid": sign, "stopped": stopped,
            "admitted": bool(legal and sign and stopped and static >= committed.FLOOR),
            "poses_sha256": committed.digest(states[:, :3]), "controls_sha256": committed.digest(controls)}, states[:, :3]


def execute(vehicle, setup, modules, log, audit=None):
    import policy

    fixed = modules[2]
    public = worker.public_setup(setup)
    field = policy.Gate(public).footprint
    package = read(SCREEN / "drive/RESULT.json")["selected"]
    requests = np.asarray(read(SCREEN / "drive/SIGNED_REQUESTS.json"))
    assert requests.shape == (package["moving_native"] + STOP * len(package["segments"]), 2)
    assert len(requests) <= CAP and np.isfinite(requests).all()
    assert np.max(abs(requests[:, 0])) <= .10
    assert np.all(abs(requests[:, 1]) <= abs(requests[:, 0]) / 1.32 + 1e-12)
    stop = np.zeros((STOP, 2))
    assert vehicle.count == 0
    committed.reference.scan(vehicle)

    def fresh():
        root = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
        initial = fixed.rpccr_pose.initial(root)
        initial["state"][4] = root["lateral_m_s"]
        return committed.control.predictor(fixed, worker.exact, public, initial)

    def move(commands, contract):
        end = vehicle.count + len(commands)
        origin, poses, value = contract
        assert origin <= vehicle.count < end <= origin + len(poses) - 1
        if audit is not None:
            audit(vehicle.count, end, contract)
        committed.advance(vehicle, commands)

    model = fresh()
    offset = 0
    for segment in package["segments"]:
        size = segment["motion_native"] + STOP
        proposal = requests[offset:offset + size]
        assert np.all(proposal[-STOP:] == 0.)
        model_proof, _ = certify(model, proposal, segment["gear"], field, policy, public)
        assert model_proof["admitted"] and model_proof["static_lower_m"] == segment["static_lower_m"]
        offset += size

    reason = "schedule_complete"
    outcome = "other_nonarrival"
    executed_gears = []
    total_motion = 0
    offset = 0
    with log.open("x", buffering=1) as stream:
        def emit(row):
            stream.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")

        for segment in package["segments"]:
            gear = segment["gear"]
            n = segment["motion_native"]
            if np.linalg.norm(vehicle.d.qvel[:2]) > .003 or abs(vehicle.d.qvel[5]) > .003 or np.max(abs(vehicle.adapter.last[2:])) > 1e-10:
                reason, outcome = "gear_interlock_refusal", "safety_refusal"
                break
            hold, poses = certify(fresh(), stop, gear, field, policy, public)
            emit({"kind": "hold", "native": vehicle.count, "gear": gear, "proof": hold})
            if not hold["admitted"]:
                assert executed_gears, "Initial certified brake failed"
                reason, outcome = "hold_refused_after_completed_stop", "safety_refusal"
                break
            retained = (vehicle.count, poses, hold)
            progressed = 0
            while progressed < n:
                start = vehicle.count
                length = min(BLOCK, n - progressed)
                commands = requests[offset + progressed:offset + progressed + length]
                assert np.min(gear * commands[:, 0]) > 0.
                proof, poses = certify(fresh(), np.vstack((commands, stop)), gear, field, policy, public)
                emit({"kind": "block", "native": start, "gear": gear, "duration": length, "proof": proof})
                if not proof["admitted"]:
                    reason, outcome = "block_motion_refused", "safety_refusal"
                    break
                retained = (start, poses, proof)
                move(commands, retained)
                progressed += length
            stop_start = vehicle.count
            assert retained[0] + len(retained[1]) - 1 == stop_start + STOP
            move(stop, retained)
            total_motion += progressed
            executed_gears.append({"gear": gear, "motion_native": progressed, "stop_native": STOP})
            emit({"kind": "stop", "native": stop_start, "gear": gear, "duration": STOP})
            assert vehicle.count == stop_start + STOP
            if progressed < n:
                break
            offset += n + STOP
        result = {"classification": outcome, "termination": reason, "motion_native": total_motion,
                  "executed_gears": executed_gears, "stop_native": STOP, "physical_steps": vehicle.count}
        emit({"kind": "terminal", **result})
    return result


def capture(drive, modules):
    driver = modules[0]
    task_path = NATIVE / "staggered_partition/TASK.json"
    known = NATIVE / "staggered_partition/PUBLIC_MAP.json"
    task = read(task_path)
    sys.path.insert(0, str(EXP / "v2513_heldout_map_native_admission"))
    from scene import create_vehicle

    original = SCOPE / "vehicle"
    vehicle = None
    stats = None
    try:
        vehicle = create_vehicle(driver, drive, task, known)
        setup = read(vehicle.out / "SETUP.json")
        assert setup == read(original / "SETUP.json") and setup["actor"] is None
        with np.load(original / "INITIAL_STATE.npz", allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial, initial["state"])
        with gzip.open(original / "SENSORS.json.gz", "rt") as stream:
            assert committed.reference.scan(vehicle) == json.load(stream)[0]
        outcome = execute(vehicle, setup, modules, drive / "SIGNED_BLOCKS.jsonl")
        stats = vehicle.finish()
        steps = outcome["physical_steps"]
        assert steps == stats["fully_recorded_native"] == stats["root_guard_native_count"]

        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == steps
        assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {
            "remote_source_barrier": True, "frozen_commit": read(OUT / "SOURCE_READBACK.json")["commit"],
            "layout": read(vehicle.out / "HELDOUT_LAYOUT_BINDING.json")})
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": METHOD, "actual_native": steps, "recorded_native": steps, "stop_native": STOP,
            "normal_native": outcome["motion_native"], "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "solver_calls": 0,
            "live_sensor_packets": len(vehicle.sensor_rows)})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), METHOD], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive)], check=True)
        distance, heading = pose(vehicle, task["goal_xy"], task["goal_yaw"])
        speed = stats["final_translation_speed_m_s"]
        if outcome["termination"] == "schedule_complete" and distance <= .45 and heading <= .15 and speed <= .03:
            outcome["classification"] = "strict_arrival"
        driver.pilot.write(drive / "RESULT.json", {**outcome, "passed": True, "terminal_distance_m": distance,
            "terminal_heading_rad": heading, "terminal_speed_m_s": speed, "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"], "new_formal_assignments": 0})
    except Exception as error:
        if vehicle is not None and stats is None:
            vehicle.finish()
        driver.pilot.write(drive / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                           "physical_steps": None if vehicle is None else vehicle.count})
        raise


def main():
    assert sys.argv[1:] == ["staggered", "capture"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        modules = committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        drive = OUT / "drive"
        drive.mkdir()
        capture(drive, modules)


if __name__ == "__main__":
    main()
