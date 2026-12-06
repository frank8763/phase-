"""Repeat balanced native MPPI queries with both routes and measure admission."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import DURATIONS, EXP, ORIGINAL, ORIGINAL_SOURCE, OUT, PHASES, ROOT, ROUTE, STOP, load


def archived_worker():
    previous = sys.modules["dispatch"]
    sys.modules["dispatch"] = load(ORIGINAL_SOURCE / "dispatch.py", "phase_v2630_original_roots")
    try:
        return load(ORIGINAL_SOURCE / "run.py", "phase_v2630_original_readout")
    finally:
        sys.modules["dispatch"] = previous


def screen(phase, source, worker, modules, manifest):
    driver, dense, fixed, _ = modules
    read, committed = worker.read, worker.committed
    saved, packet, setup, public, _, _ = source.restore(
        phase, worker.prefix.saved_vehicle, worker.exact, dense)
    expected = read(ORIGINAL / "drive/RESULT.json")["phases"][phase]
    assert saved.count == expected["departure_native"] and saved.maximum_ctrl_error == 0.
    task = read(ROUTE / f"horizontal_{phase}_limit/TASK.json")
    path = np.asarray(task["path"])
    x, y, yaw = saved.body()[:3]
    rear = np.array([x - .30 * math.cos(yaw), y - .30 * math.sin(yaw)])
    index = min(int(np.argmin(np.linalg.norm(path[:, :2] - rear, axis=1))), len(path) - 2)
    start_indices = {"original": 0, "nearest_suffix": index}
    blocks = (("original", "nearest_suffix", "nearest_suffix", "original"),
              ("nearest_suffix", "original", "original", "nearest_suffix")) * 3

    import policy

    tracker = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    _, history, fault = committed.control.geometry_screen.phase_history(tracker, saved.sensor_rows)
    assert fault is None
    epoch = packet["time"]
    ages = np.arange(DURATIONS[-1] + STOP + 1) * committed.shared.DT
    envelopes = committed.shared.hull(tracker, history, epoch, ages, worker.periodic, policy.union_belief)
    lower, upper = envelopes["periodic_history"]
    root = fixed.live_origin(saved, epoch)
    field = policy.Gate(public).footprint
    brake, _ = committed.zero_proof(fixed.ProductionGate(public), policy, field, root,
                                    (lower[:STOP + 1], upper[:STOP + 1]))
    assert brake == expected["common_standalone_brake"] and brake["admitted"]

    trials = []
    checked = {}
    old = expected["proposals"]["MPPI"]
    for block, order in enumerate(blocks):
        for offset, label in enumerate(order):
            begin = start_indices[label]
            folder = OUT / "solvers" / phase / f"{block:02d}-{offset:02d}"
            inputs = folder / "inputs"
            inputs.mkdir(parents=True)
            (inputs / "SETUP.json").write_text(json.dumps(public, sort_keys=True) + "\n")
            view = worker.native.ControllerView(saved, packet, inputs)
            query = worker.native.native_query(
                driver, manifest, "MPPI", {"path": path[begin:].tolist(), "goal_xy": task["goal_xy"]}, view, folder)
            if "command" in query:
                query["command"] = [float(value) if math.isfinite(value) else str(value) for value in query["command"]]
            output = {"block": block, "position_in_block": offset, "route": label, "start_index": begin, "query": query}
            trials.append(output)
            if query["status"] != "in_domain":
                continue
            assert query["native_receipt"]["costmap_sha256"] == old["native_receipt"]["costmap_sha256"]
            if query["command"][0] < .005:
                continue
            command = tuple(query["command"])
            key = str(command)
            output["certificate_key"] = key
            if key in checked:
                continue
            horizons = {}
            for length in DURATIONS:
                requests = np.vstack((np.broadcast_to(command, (length, 2)), np.zeros((STOP, 2))))
                end = len(requests) + 1
                proof, _, states = committed.sequence_proof(
                    fixed, worker.exact, public, policy, field, root, (lower[:end], upper[:end]), requests)
                remaining = math.dist(states[-1, :2], task["goal_xy"])
                horizons[str(length)] = {"proof": proof, "remaining_m": remaining,
                                         "progress_m": expected["root_goal_distance_m"] - remaining}
            checked[key] = horizons
    truth = worker.exact.actor_at(setup["actor"], epoch + ages)
    gaps = np.maximum(0., np.maximum(lower - truth, truth - upper)).max(axis=1)
    for item in checked.values():
        for length, proof in item.items():
            proof["actor_coverage_gap_m"] = float(gaps[:int(length) + STOP + 1].max())
    counts = {}
    for label in start_indices:
        selected = [entry for entry in trials if entry["route"] == label]
        counts[label] = {
            "queries": len(selected),
            "in_domain": sum(entry["query"]["status"] == "in_domain" for entry in selected),
            "positive_ge_0_005": sum("certificate_key" in entry for entry in selected),
            "nonzero_progress_admitted": sum(any(
                 value["proof"]["admitted"] and value["progress_m"] >= .10 and value["actor_coverage_gap_m"] <= 1e-7
                 for value in checked.get(entry.get("certificate_key"), {}).values()) for entry in selected),
        }
    return {"root_native": saved.count, "relative_path_idx": index,
            "nearest_waypoint_offset_m": math.dist(path[index, :2], rear), "trials": trials, "counts": counts,
            "positive_certificates": checked, "actor_coverage_gap_m": float(gaps.max()), "complete_brake": brake}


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
        source = archived_worker()
        worker = common.bind_worker()
        modules = worker.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        data = {phase: screen(phase, source, worker, modules, manifest) for phase in PHASES}
        output = OUT / "drive/RESULT.json"
        output.parent.mkdir()
        base.record.save(output, base.record.transport.encoded({
            "completed": True, "phases": data, "new_physical_steps": 0, "new_formal_assignments": 0,
            "physical_authority": False}))


if __name__ == "__main__":
    main()
