"""Apply the original static terminal arc bank to audited saved roots."""
import hashlib
import math
import os
import sys

import numpy as np

from dispatch import BANK, EXP, OUT, PARENT, QUALIFICATION, ROOT, load


def bind_reference():
    source = EXP / "v2637_staggered_signed_reference_physical"
    original = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", "v2792_reference_config")
        return load(source / "run.py", "v2792_reference_predictor")
    finally:
        sys.modules["dispatch"] = original


def evaluate(base, runner, environment, case, method, row):
    import policy

    worker = runner.worker
    _, dense, fixed, _ = environment
    folder = PARENT / case / method.lower() / "drive/vehicle"
    setup = base.read(folder / "SETUP.json")
    task = base.read(QUALIFICATION / case / "TASK.json")
    assert setup["actor"] is None and setup["case"]["goal_xy"] == task["goal_xy"]
    public = worker.public_setup(setup)
    vehicle, trace, _, packets, commands, _ = worker.prefix.recorded_vehicle(folder, setup, dense)
    assert len(commands) == row["physical_steps"] and row["stop_native"] == runner.STOP == 2200
    assert all(command[1:3] == [0., 0.] and not command[5] for command in commands[-runner.STOP:])
    assert float(trace["clearance"].min()) >= .15 and float(trace["self_margin"].min()) >= -1e-10
    for _, speed, turn, _, _, stale in commands:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(speed, turn, stale)
    packet = vehicle.scan()
    assert packet == packets[-1] and vehicle.maximum_ctrl_error <= 1e-8
    field = policy.Gate(public).footprint
    goal, yaw = task["goal_xy"], task["goal_yaw"]
    distance, heading = runner.pose(vehicle, goal, yaw)
    assert abs(distance - row["terminal_distance_m"]) <= 1e-12
    assert abs(heading - row["terminal_heading_rad"]) <= 1e-12

    result = {"root_native": vehicle.count, "initial_distance_m": distance, "initial_heading_rad": heading,
              "actuator_reconstruction_error": vehicle.maximum_ctrl_error, "standalone_brake": None,
              "attempts": [], "selected_forward": None, "selected_signed": None}
    if np.linalg.norm(vehicle.d.qvel[:2]) > .003 or abs(vehicle.d.qvel[5]) > .003 or np.max(abs(vehicle.adapter.last[2:])) > 1e-10:
        return {**result, "screen_disposition": "root_not_stopped"}

    def predictor():
        root = fixed.live_origin(vehicle, packet["time"])
        initial = fixed.rpccr_pose.initial(root)
        initial["state"][4] = root["lateral_m_s"]
        return runner.committed.control.predictor(fixed, worker.exact, public, initial)

    stop = np.zeros((runner.STOP, 2))
    hold, _ = runner.certify(predictor(), stop, 1, field, policy, public)
    result["standalone_brake"] = hold
    if not hold["admitted"]:
        return {**result, "screen_disposition": "standalone_brake_refused"}
    for speed in BANK.SPEEDS:
        gear = int(math.copysign(1, speed))
        turn = math.copysign(abs(speed) / 1.32, -math.remainder(vehicle.body()[2] - yaw, math.tau))
        for length in BANK.DURATIONS:
            requests = np.vstack((np.broadcast_to((speed, turn), (length, 2)), stop))
            proof, poses = runner.certify(predictor(), requests, gear, field, policy, public)
            end_distance = math.dist(poses[-1, :2], goal)
            end_heading = abs(math.remainder(poses[-1, 2] - yaw, math.tau))
            result["attempts"].append({"command": [speed, turn], "duration_native": length, "gear": gear,
                                       "terminal_distance_m": end_distance, "terminal_heading_rad": end_heading,
                                       "proof": proof, "modeled_strict_endpoint": proof["admitted"] and end_distance <= .45 and end_heading <= .15,
                                       "qualified": proof["admitted"] and end_distance <= .34 and end_heading <= .10})
    qualified = [row for row in result["attempts"] if row["qualified"]]

    def rank(row):
        return row["duration_native"], row["terminal_heading_rad"]

    result["selected_forward"] = min((row for row in qualified if row["gear"] == 1), key=rank, default=None)
    result["selected_signed"] = min(qualified, key=rank, default=None)
    return {**result, "screen_disposition": "completed"}


if __name__ == "__main__":
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, digest in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        entries = base.read(OUT / "ASSIGNMENTS.json")
        output = OUT / "drive"
        output.mkdir()
        try:
            runner = bind_reference()
            environment = runner.committed.reference.modules()
            sys.path.insert(0, str(environment[0].OLD))
            for label, entry in entries.items():
                if entry["screen_eligibility"] == "eligible":
                    entry["screen"] = evaluate(base, runner, environment, entry["layout"], entry["method"], entry["prior"])
            base.record.save(output / "RESULT.json", base.record.transport.encoded({
                "completed": True, "entries": entries, "new_vehicle_steps": 0, "new_native_queries": 0,
                "new_physical_replay_steps": 0, "new_formal_assignments": 0,
            }))
        except Exception as error:
            base.record.save(output / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0,
            }))
            raise
