"""Screen fixed forward arcs and complete stops using causal saved observations."""
import hashlib
import math
import os
import sys

import numpy as np

from dispatch import DURATIONS, EXP, FORWARD_SPEEDS, OUT, PARENT, ROOT, STOP, load


def comparison():
    path = EXP / "v2734_east_dynamic_paired_transfer"
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(path / "dispatch.py", "east_terminal_pair_config")
        return load(path / "run.py", "east_terminal_pair")
    finally:
        sys.modules["dispatch"] = previous


def screen(base, pair, worker, environment, policy, label, row):
    _, dense, fixed, _ = environment
    committed = worker.committed
    assert committed.STOP == STOP and committed.FLOOR == .24353421020226934
    folder = PARENT / label / "drive/vehicle"
    setup = base.read(folder / "SETUP.json")
    task = pair.public_task(pair.ZERO / row["phase"] / "TASK.json")
    public = {key: setup[key] for key in pair.reference.PUBLIC_KEYS}
    vehicle, trace, _, packets, commands, contacts = worker.prefix.recorded_vehicle(folder, setup, dense)
    assert len(commands) == row["physical_steps"] and len(contacts) == len(commands) + 1
    assert float(trace["clearance"].min()) >= .15 and float(trace["self_margin"].min()) >= -1e-10
    assert all(command[1:3] == [0., 0.] and not command[5] for command in commands[-STOP:])
    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    history = []
    for native in range(len(commands) + 1):
        if native % 5 == 0:
            packet = vehicle.scan()
            actor.observe({key: packet[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")})
            estimate = actor.axis_gate.estimate
            if estimate is not None and native % 50 == 0:
                cells = np.asarray(estimate["outer_state_cells"])
                history.append((packet["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
        if native < len(commands):
            _, speed, turn, _, _, stale = commands[native]
            vehicle.step(speed, turn, stale)
    assert vehicle.count == len(commands) and packet == packets[-1] and packet["native_tick"] == vehicle.count
    assert vehicle.maximum_ctrl_error == 0.
    distance, heading = committed.reference.distance(vehicle, task)
    assert abs(distance - row["terminal_distance_m"]) <= 1e-12 and abs(heading - row["terminal_heading_error_rad"]) <= 1e-12
    data = {"root_native": vehicle.count, "root_distance_m": distance, "root_heading_rad": heading,
            "actuator_reconstruction_error": vehicle.maximum_ctrl_error, "attempts": [], "selected": None}
    if not pair.stopped(vehicle):
        return {**data, "screen_disposition": "root_not_stopped"}

    root = fixed.live_origin(vehicle, packet["time"])
    ages = np.arange(max(DURATIONS) + STOP + 1) * committed.shared.DT
    hulls = committed.shared.hull(actor, history, packet["time"], ages, worker.periodic, policy.union_belief)
    mode = next(name for name in ("periodic_history", "axis_cells", "public_strip") if hulls[name] is not None)
    lower, upper = hulls[mode]
    field = policy.Gate(public).footprint
    hold, _ = committed.zero_proof(fixed.ProductionGate(public), policy, field, root, (lower[:STOP + 1], upper[:STOP + 1]))
    data.update(forecast=mode, standalone_brake=hold)
    assert hold["predicted_steps"] == STOP and hold["native"] == vehicle.count
    if not hold["admitted"]:
        return {**data, "screen_disposition": "standalone_brake_refused"}

    brake = np.zeros((STOP, 2))
    yaw = vehicle.body()[2]
    yaw_difference = math.remainder(task["goal_yaw"] - yaw, math.tau)
    for speed in FORWARD_SPEEDS:
        turn = math.copysign(speed / 1.32, yaw_difference)
        for duration in DURATIONS:
            requests = np.vstack((np.broadcast_to((speed, turn), (duration, 2)), brake))
            points = duration + STOP + 1
            proof, _, states = committed.sequence_proof(fixed, worker.exact, public, policy, field, root,
                                                        (lower[:points], upper[:points]), requests)
            assert proof["predicted_steps"] == duration + STOP and proof["native"] == vehicle.count
            end_distance = math.dist(states[-1, :2], task["goal_xy"])
            end_heading = abs(math.remainder(states[-1, 2] - task["goal_yaw"], math.tau))
            data["attempts"].append({"command": [speed, turn], "motion_native": duration, "terminal_distance_m": end_distance,
                                     "terminal_heading_rad": end_heading, "proof": proof,
                                     "requests_sha256": committed.digest(requests),
                                     "strict_endpoint": proof["admitted"] and end_distance <= .45 and end_heading <= .15,
                                     "qualified": proof["admitted"] and end_distance <= .34 and end_heading <= .10})

    eligible = [item for item in data["attempts"] if item["qualified"]]
    candidate = min(eligible, key=lambda item: (item["motion_native"], item["terminal_heading_rad"]), default=None)
    # Actor truth is accessed only after the causal predictions and ranking.
    centers = worker.exact.actor_at(setup["actor"], packet["time"] + ages)
    gap = float(max(0., np.maximum(lower - centers, centers - upper).max()))
    data["actor_coverage_gap_m"] = gap
    if gap > 1e-7:
        return {**data, "screen_disposition": "actor_coverage_failed"}
    return {**data, "screen_disposition": "completed", "selected": candidate}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, sha in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        sys.path.insert(1, str(EXP / "v2281_strong_common_comparison"))
        output = OUT / "drive"
        output.mkdir()
        try:
            old = comparison()
            _, _, worker, environment = old.modules()
            import policy

            entries = base.read(OUT / "ASSIGNMENTS.json")
            for label, entry in entries.items():
                if entry["eligibility"] == "eligible":
                    entry["screen"] = screen(base, old, worker, environment, policy, label, entry["prior"])
            completed = all(entry.get("screen", {}).get("screen_disposition") != "actor_coverage_failed" for entry in entries.values())
            base.record.save(output / "RESULT.json", base.record.transport.encoded({"completed": completed, "entries": entries,
                "new_vehicle_steps": 0, "new_native_queries": 0, "new_physical_replay_steps": 0, "new_formal_assignments": 0}))
        except Exception as error:
            base.record.save(output / "FAILURE.json", base.record.transport.encoded(
                {"error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0}))
            raise


if __name__ == "__main__":
    main()
