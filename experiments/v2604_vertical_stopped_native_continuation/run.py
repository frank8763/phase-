"""Screen new native progress using the original safety checks from audited stops."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import DURATIONS, EXP, LABELS, OUT, ROOT, bind_worker, load, physical


def screen(method, scope, label, worker, modules, base, manifest):
    driver, dense, fixed, _ = modules
    reference = worker.committed.reference
    retained = scope / label / "drive"
    folder = retained / "vehicle"
    setup = worker.read(folder / "SETUP.json")
    public = worker.public_setup(setup)
    vehicle, trace, _, packets, commands, _ = worker.prefix.recorded_vehicle(folder, setup, dense)
    previous = worker.read(retained / "RESULT.json")
    assert previous["passed"] and previous["physical_steps"] == len(commands)
    assert previous["stop_native"] == physical.STOP and previous["replay_error"] == 0.
    for command in commands:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(command[1], command[2], command[5])
    observation = vehicle.scan()
    assert observation == packets[-1] and observation["time"] == trace["time"][-1]
    assert vehicle.maximum_ctrl_error == 0.
    assert np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03
    assert abs(trace["qvel"][-50:, 5]).max() <= .03
    task = worker.read(physical.ROUTE / "horizontal_west_limit/TASK.json")
    pose = vehicle.body()
    distance = math.dist(pose[:2], task["goal_xy"])
    assert abs(distance - previous["terminal_distance_m"]) <= 1e-10
    rear = np.asarray(pose[:2]) - .3 * np.array([math.cos(pose[2]), math.sin(pose[2])])
    route = np.asarray(task["path"])
    begin = int(np.argmin(np.linalg.norm(route[:, :2] - rear, axis=1)))
    begin = min(begin, len(route) - 2)
    solver_task = {"path": route[begin:].tolist(), "goal_xy": task["goal_xy"]}
    result = {"root_native": vehicle.count, "goal_distance_before_m": distance, "route_suffix_index": begin,
              "standalone_brake": None, "envelope": None, "horizons": {}, "eligible_durations": []}
    import policy

    tracker = reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    first, history, fault = worker.committed.control.geometry_screen.phase_history(tracker, vehicle.sensor_rows)
    result.update(first_track_native=first, tracking_fault=fault)
    if fault is not None:
        result["status"] = "tracking_fault"
        return result
    ages = np.arange(DURATIONS[-1] + physical.STOP + 1) * worker.committed.shared.DT
    age_zero = observation["time"]
    envelopes = worker.committed.shared.hull(tracker, history, age_zero, ages, worker.periodic, policy.union_belief)
    mode = next(name for name in ("periodic_history", "axis_cells", "public_strip") if envelopes[name] is not None)
    lower, upper = envelopes[mode]
    result["envelope"] = mode
    root = fixed.live_origin(vehicle, age_zero)
    field, gate = policy.Gate(public).footprint, fixed.ProductionGate(public)
    brake, _ = worker.committed.zero_proof(
        gate, policy, field, root, (lower[:physical.STOP + 1], upper[:physical.STOP + 1]))
    result["standalone_brake"] = brake
    if not brake["admitted"]:
        result["status"] = "standalone_brake_refused"
        return result
    work = OUT / "solvers" / label / "inputs"
    work.mkdir(parents=True)
    (work / "SETUP.json").write_text(json.dumps(public, sort_keys=True) + "\n")
    view = worker.native.ControllerView(vehicle, observation, work)
    proposal = worker.native.native_query(driver, manifest, method, solver_task, view, work.parent)
    if "command" in proposal:
        proposal["command"] = [value if math.isfinite(value) else str(value) for value in proposal["command"]]
    result.update(native_query=proposal, status=proposal["status"])
    if proposal["status"] != "in_domain":
        return result
    for length in DURATIONS:
        controls = np.vstack((np.broadcast_to(proposal["command"], (length, 2)), np.zeros((physical.STOP, 2))))
        limit = len(controls) + 1
        proof, _, states = worker.committed.sequence_proof(
            fixed, worker.exact, public, policy, field, root, (lower[:limit], upper[:limit]), controls)
        terminal = states[-1]
        goal_distance = math.dist(terminal[:2], task["goal_xy"])
        heading = abs(math.remainder(terminal[2] - task["goal_yaw"], math.tau))
        speed = float(np.linalg.norm(terminal[3:5]))
        result["horizons"][str(length)] = {"proof": proof, "modeled_progress_m": distance - goal_distance,
            "modeled_remaining_m": goal_distance, "modeled_heading_rad": heading, "modeled_speed_m_s": speed,
            "modeled_whole_goal": bool(proof["admitted"] and goal_distance <= .45 and heading <= .15 and speed <= .03)}

    # The registered actor law is evaluator evidence, consulted after the proposals and certificates.
    truth = worker.exact.actor_at(setup["actor"], age_zero + ages)
    gap = float(max(0., np.maximum(lower - truth, truth - upper).max()))
    result["actor_schedule_coverage_gap_m"] = gap
    result["eligible_durations"] = [
        int(length) for length, row in result["horizons"].items()
        if gap <= 1e-7 and row["proof"]["admitted"] and row["modeled_progress_m"] >= .10]
    result["status"] = "forecast_coverage_failed" if gap > 1e-7 else "screened"
    return result


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    worker = bind_worker()
    modules = worker.committed.reference.modules()
    sys.path.insert(0, str(modules[0].OLD))
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, sha in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        roots = {method: screen(method, scope, label, worker, modules, base, manifest)
                 for method, (scope, _, label) in LABELS.items()}
        output = OUT / "drive/RESULT.json"
        output.parent.mkdir()
        base.record.save(output, base.record.transport.encoded({
            "completed": True, "roots": roots, "new_physical_steps": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
