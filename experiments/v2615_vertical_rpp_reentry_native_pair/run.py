"""Compare old and rebuilt public routes at the same measured RPP root."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import COMMON, DURATIONS, EXP, GEOMETRY, OUT, ROOT, ROOT_DRIVE, ROOT_NATIVE, STOP, load


def screen(worker, modules, manifest):
    driver, dense, fixed, _ = modules
    read, committed = worker.read, worker.committed
    folder = ROOT_DRIVE / "vehicle"
    setup = read(folder / "SETUP.json")
    public = worker.public_setup(setup)
    vehicle, trace, _, packets, commands, _ = worker.prefix.recorded_vehicle(folder, setup, dense)
    assert len(commands) == ROOT_NATIVE and read(ROOT_DRIVE / "RESULT.json")["passed"]
    for command in commands:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(command[1], command[2], command[5])
    observation = vehicle.scan()
    assert observation == packets[-1] and observation["time"] == trace["time"][-1]
    assert vehicle.maximum_ctrl_error == 0.
    assert np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03
    assert abs(trace["qvel"][-50:, 5]).max() <= .03

    original = read(COMMON / "TASK.json")
    geometry = read(GEOMETRY / "drive/RESULT.json")
    rebuilt = geometry["forward_search"]["task"]
    pose = vehicle.body()
    rear = np.asarray(pose[:2]) - .30 * np.array([math.cos(pose[2]), math.sin(pose[2])])
    np.testing.assert_allclose([*rear, pose[2]], geometry["measured_rear_pose"], rtol=0., atol=1e-12)
    assert original["goal_xy"] == rebuilt["goal_xy"] and original["goal_yaw"] == rebuilt["goal_yaw"]
    original_path = np.asarray(original["path"])
    begin = min(int(np.argmin(np.linalg.norm(original_path[:, :2] - rear, axis=1))), len(original_path) - 2)
    distance = math.dist(pose[:2], original["goal_xy"])

    import policy

    tracker = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    first, history, fault = committed.control.geometry_screen.phase_history(tracker, vehicle.sensor_rows)
    assert fault is None
    epoch = observation["time"]
    ages = np.arange(DURATIONS[-1] + STOP + 1) * committed.shared.DT
    envelopes = committed.shared.hull(tracker, history, epoch, ages, worker.periodic, policy.union_belief)
    mode = next(name for name in ("periodic_history", "axis_cells", "public_strip") if envelopes[name] is not None)
    lower, upper = envelopes[mode]
    root = fixed.live_origin(vehicle, epoch)
    field = policy.Gate(public).footprint
    brake, _ = committed.zero_proof(fixed.ProductionGate(public), policy, field, root,
                                    (lower[:STOP + 1], upper[:STOP + 1]))
    results = {}
    if brake["admitted"]:
        sys.path.insert(0, str(driver.OLD))
        for label, path in (("original", original_path[begin:].tolist()), ("rebuilt", rebuilt["path"])):
            folder = OUT / "solvers" / label
            inputs = folder / "inputs"
            inputs.mkdir(parents=True)
            (inputs / "SETUP.json").write_text(json.dumps(public, sort_keys=True) + "\n")
            view = worker.native.ControllerView(vehicle, observation, inputs)
            task = {"path": path, "goal_xy": original["goal_xy"]}
            query = worker.native.native_query(driver, manifest, "RPP", task, view, folder)
            if "command" in query:
                query["command"] = [value if math.isfinite(value) else str(value) for value in query["command"]]
            row = {"query": query, "horizons": {}, "eligible_durations": []}
            if query["status"] == "in_domain":
                for length in DURATIONS:
                    requests = np.vstack((np.broadcast_to(query["command"], (length, 2)), np.zeros((STOP, 2))))
                    end = len(requests) + 1
                    proof, _, states = committed.sequence_proof(
                        fixed, worker.exact, public, policy, field, root, (lower[:end], upper[:end]), requests)
                    terminal = states[-1]
                    remaining = math.dist(terminal[:2], original["goal_xy"])
                    heading = abs(math.remainder(terminal[2] - original["goal_yaw"], math.tau))
                    row["horizons"][str(length)] = {
                        "proof": proof, "progress_m": distance - remaining, "remaining_m": remaining,
                        "heading_error_rad": heading,
                        "terminal_pose_qualified": bool(proof["admitted"] and remaining <= .45 and heading <= .15),
                    }
            results[label] = row

    # The actor law supplies only the independent coverage witness.
    truth = worker.exact.actor_at(setup["actor"], epoch + ages)
    gaps = np.maximum(0., np.maximum(lower - truth, truth - upper)).max(axis=1)
    for row in results.values():
        for length, certificate in row["horizons"].items():
            gap = float(gaps[:int(length) + STOP + 1].max())
            certificate["actor_coverage_gap_m"] = gap
            if gap <= 1e-7 and certificate["proof"]["admitted"] and certificate["progress_m"] >= .10:
                row["eligible_durations"].append(int(length))
    return {
        "completed": True, "root_native": vehicle.count, "root_goal_distance_m": distance,
        "original_route_suffix_index": begin, "envelope": mode, "first_track_native": first,
        "standalone_brake": brake, "actor_coverage_gap_m": float(gaps.max()), "routes": results,
        "physical_authority": False, "new_physical_steps": 0, "new_formal_assignments": 0,
    }


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    common = load(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, sha in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        worker = common.bind_worker()
        result = screen(worker, worker.committed.reference.modules(), manifest)
        output = OUT / "drive/RESULT.json"
        output.parent.mkdir()
        base.record.save(output, base.record.transport.encoded(result))


if __name__ == "__main__":
    main()
