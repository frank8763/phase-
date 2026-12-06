"""Separate static motion geometry from arrival time at two verified roots."""
import hashlib
import itertools
import math
import os
import sys

import numpy as np

from dispatch import ARC_LENGTHS, BASELINE, CURVATURES, DWA_LENGTHS, EXP, OUT, PARENT, ROOT, SPEEDS, WAITS, load


def evaluate(method, worker, modules, physical):
    label = "west-" + method.lower()
    drive = PARENT / label / "drive"
    folder = drive / "vehicle"
    setup = worker.read(folder / "SETUP.json")
    public = worker.public_setup(setup)
    _, dense, fixed, _ = modules
    vehicle, trace, _, packets, commands, _ = worker.prefix.recorded_vehicle(folder, setup, dense)
    prior = worker.read(drive / "RESULT.json")
    assert prior["passed"] and prior["replay_error"] == 0. and len(commands) == prior["physical_steps"] == 15515
    stop = physical.STOP
    assert prior["stop_native"] == stop
    for command in commands:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(command[1], command[2], command[5])
    observation = vehicle.scan()
    assert observation == packets[-1] and observation["time"] == trace["time"][-1]
    assert vehicle.maximum_ctrl_error == 0. and vehicle.count == prior["physical_steps"]
    assert np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03
    assert abs(trace["qvel"][-50:, 5]).max() <= .03
    task = worker.read(physical.ROUTE / "horizontal_west_limit/TASK.json")
    distance = math.dist(vehicle.body()[:2], task["goal_xy"])
    assert abs(distance - prior["terminal_distance_m"]) <= 1e-10
    import policy

    committed = worker.committed
    shared = committed.shared
    tracker = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    _, history, fault = committed.control.geometry_screen.phase_history(tracker, vehicle.sensor_rows)
    assert fault is None
    epoch = observation["time"]
    longest = max(1600, WAITS[-1] + DWA_LENGTHS[-1] if method == "DWA" else ARC_LENGTHS[-1]) + stop
    ages = np.arange(longest + 1) * shared.DT
    envelopes = shared.hull(tracker, history, epoch, ages, worker.periodic, policy.union_belief)
    assert envelopes["periodic_history"] is not None
    lower, upper = envelopes["periodic_history"]

    def actor_box(steps):
        return lower[:steps + 1], upper[:steps + 1]

    root = fixed.live_origin(vehicle, epoch)
    field, gate = policy.Gate(public).footprint, fixed.ProductionGate(public)
    standalone, _ = committed.zero_proof(gate, policy, field, root, actor_box(stop))
    frozen = worker.read(BASELINE / "drive/RESULT.json")["roots"][method]
    assert standalone == frozen["standalone_brake"] and standalone["admitted"]
    native = frozen["native_query"]["command"]
    stop_commands = np.zeros((stop, 2))

    def measure(wait, length, command, describe):
        requests = np.vstack((np.zeros((wait, 2)), np.broadcast_to(command, (length, 2)), stop_commands))
        proof, _, states = committed.sequence_proof(
            fixed, worker.exact, public, policy, field, root, actor_box(len(requests)), requests)
        terminal = states[-1]
        remaining = math.dist(terminal[:2], task["goal_xy"])
        item = {"wait_native": wait, "motion_native": length, "command": list(command),
                "modeled_progress_m": distance - remaining, "modeled_remaining_m": remaining, "proof": proof}
        if describe:
            static = policy.pose_values(field, states[:, :3]) - shared.GEOMETRY_PADDING
            worst = int(np.argmin(static))
            item.update(worst_static_offset_native=worst, worst_static_pose=states[worst, :3].tolist(),
                        modeled_heading_rad=abs(math.remainder(terminal[2] - task["goal_yaw"], math.tau)))
        return item

    reference = measure(0, 1600, native, True)
    assert reference["proof"] == frozen["horizons"]["1600"]["proof"]
    assert not reference["proof"]["admitted"]
    waits = []
    results = []
    if method == "RPP":
        for velocity, curvature, steps in itertools.product(SPEEDS, CURVATURES, ARC_LENGTHS):
            row = measure(0, steps, (velocity, velocity * curvature), True)
            row["curvature_per_m"] = curvature
            results.append(row)
    else:
        for wait in WAITS:
            fallback = standalone if not wait else measure(wait, 0, (0., 0.), False)["proof"]
            waits.append({"wait_native": wait, "wait_and_stop": fallback})
            if fallback["admitted"]:
                for length in DWA_LENGTHS:
                    results.append(measure(wait, length, native, False))

    # The actor law is consulted after all admissibility and motion predictions.
    truth = worker.exact.actor_at(setup["actor"], epoch + ages)
    violation = np.maximum(0., np.maximum(lower - truth, truth - upper)).max(axis=1)
    gap_prefix = np.maximum.accumulate(violation)
    for item in waits:
        item["actor_coverage_gap_m"] = float(gap_prefix[item["wait_native"] + stop])
    for item in results:
        gap = float(gap_prefix[item["wait_native"] + item["motion_native"] + stop])
        item["actor_coverage_gap_m"] = gap
        item["eligible"] = bool(gap <= 1e-7 and item["proof"]["admitted"] and item["modeled_progress_m"] >= .10)
    eligible = [row for row in results if row["eligible"]]
    if method == "RPP":
        selected = max(eligible, key=lambda row: row["modeled_progress_m"], default=None)
    else:
        selected = min(eligible, key=lambda row: (row["wait_native"], -row["modeled_progress_m"]), default=None)
    return {"root_native": vehicle.count, "root_goal_distance_m": distance,
            "standalone_brake": standalone, "native_control": reference, "waits": waits,
            "candidates": results, "eligible_count": len(eligible), "selected": selected}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    common = load(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py")
    worker = common.bind_worker()
    modules = worker.committed.reference.modules()
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        roots = {method: evaluate(method, worker, modules, common.physical) for method in ("RPP", "DWA")}
        output = OUT / "drive/RESULT.json"
        output.parent.mkdir()
        base.record.save(output, base.record.transport.encoded({
            "completed": True, "roots": roots, "new_physical_steps": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
