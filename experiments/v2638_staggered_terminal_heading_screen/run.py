"""Use recorded state and actuator memory to isolate the terminal yaw miss."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import DURATIONS, EXP, OUT, REFERENCE, ROOT, SPEEDS, load


def frozen_reference():
    path = EXP / "v2637_staggered_signed_reference_physical"
    current = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(path / "dispatch.py")
        return load(path / "run.py")
    finally:
        sys.modules["dispatch"] = current


def screen(base, runner):
    worker = runner.worker
    driver, dense, fixed, _ = runner.committed.reference.modules()
    sys.path.insert(0, str(driver.OLD))
    import policy

    folder = REFERENCE / "vehicle"
    previous = runner.read(REFERENCE / "RESULT.json")
    setup = runner.read(folder / "SETUP.json")
    task = runner.read(runner.NATIVE / "staggered_partition/TASK.json")
    assert setup["known"]["layout_id"] == task["layout_id"]
    assert setup["case"]["goal_xy"] == task["goal_xy"] and setup["actor"] is None
    public = worker.public_setup(setup)
    vehicle, trace, _, packets, commands, _ = worker.prefix.recorded_vehicle(folder, setup, dense)
    field = policy.Gate(public).footprint
    selected = runner.read(runner.SCREEN / "drive/RESULT.json")["selected"]
    requests = np.asarray(runner.read(runner.SCREEN / "drive/SIGNED_REQUESTS.json"))
    yaw_goal = task["goal_yaw"]

    def heading(yaw):
        return math.remainder(float(yaw) - yaw_goal, math.tau)

    def predictor():
        state = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
        initial = fixed.rpccr_pose.initial(state)
        initial["state"][4] = state["lateral_m_s"]
        return runner.committed.control.predictor(fixed, worker.exact, public, initial)

    vehicle.scan()
    original = predictor()
    actual = runner.committed.shared.poses(trace["qpos"])
    boundaries, offset = [], 0
    for segment in selected["segments"]:
        before = offset + segment["motion_native"]
        after = before + runner.STOP
        proof, states = runner.certify(original, requests[offset:after], segment["gear"], field, policy, public)
        assert proof["admitted"] and proof["static_lower_m"] == segment["static_lower_m"]
        modeled_pre = heading(states[before - offset, 2])
        measured_pre = heading(actual[before - 1, 2])
        modeled_post = heading(states[-1, 2])
        measured_post = heading(actual[after - 1, 2])
        boundaries.append({"gear": segment["gear"], "brake_start": before, "brake_end": after,
                           "modeled_heading_before_rad": modeled_pre, "actual_heading_before_rad": measured_pre,
                           "modeled_heading_after_rad": modeled_post, "actual_heading_after_rad": measured_post,
                           "heading_error_before_brake_rad": math.remainder(measured_pre - modeled_pre, math.tau),
                           "heading_error_after_brake_rad": math.remainder(measured_post - modeled_post, math.tau)})
        offset = after
    assert offset == len(commands) == previous["physical_steps"]
    assert abs(boundaries[-1]["modeled_heading_after_rad"]) <= .15
    for _, speed, turn, _, _, stale in commands:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(speed, turn, stale)
    assert vehicle.scan() == packets[-1] and vehicle.maximum_ctrl_error == 0.
    distance, terminal_yaw = runner.pose(vehicle, task["goal_xy"], yaw_goal)
    assert (distance, terminal_yaw) == (previous["terminal_distance_m"], previous["terminal_heading_rad"])
    assert terminal_yaw > .15 and distance <= .45

    stop = np.zeros((runner.STOP, 2))
    hold, _ = runner.certify(predictor(), stop, 1, field, policy, public)
    assert hold["admitted"]
    attempts = []
    for speed in SPEEDS:
        gear = int(math.copysign(1, speed))
        turn = math.copysign(abs(speed) / 1.32, -heading(vehicle.body()[2]))
        for duration in DURATIONS:
            proposed = np.vstack((np.broadcast_to([speed, turn], (duration, 2)), stop))
            proof, states = runner.certify(predictor(), proposed, gear, field, policy, public)
            last = states[-1]
            distance = math.dist(last[:2], task["goal_xy"])
            error = abs(heading(last[2]))
            attempts.append({"command": [speed, turn], "duration_native": duration, "gear": gear,
                             "terminal_distance_m": distance, "terminal_heading_rad": error, "proof": proof,
                             "qualified": proof["admitted"] and distance <= .34 and error <= .10})
    choice = min((row for row in attempts if row["qualified"]),
                 key=lambda row: (row["duration_native"], row["terminal_heading_rad"]), default=None)
    drive = OUT / "drive"
    drive.mkdir()
    if choice is not None:
        motion = [choice["command"]] * choice["duration_native"]
        payload = [*motion, *stop.tolist()]
        (drive / "CORRECTION_REQUESTS.json").write_text(json.dumps(payload, separators=(",", ":")) + "\n")
    base.record.save(drive / "RESULT.json", base.record.transport.encoded({
        "completed": True, "root_native": vehicle.count, "full_stop_native": runner.STOP, "hold": hold,
        "recorded_heading_gate_passed": False, "gear_boundaries": boundaries, "attempts": attempts,
        "selected": choice, "reconstructed_allocator_error": vehicle.maximum_ctrl_error,
        "new_physical_steps": 0, "new_formal_assignments": 0}))


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        runner = frozen_reference()
        screen(base, runner)


if __name__ == "__main__":
    main()
