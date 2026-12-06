"""Compare one new MPPI screen with the archived common west departure root."""
import gzip
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import EXP, OUT, PARENT, ROOT, TICK, WAITING, load


def contents(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def pair_module():
    source = EXP / "v2747_west_dynamic_paired_transfer"
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", "phase_v2778_west_config")
        return load(source / "run.py", "phase_v2778_west_pair")
    finally:
        sys.modules["dispatch"] = previous


def audit_common():
    folders = [PARENT / label / "drive/vehicle" for label in WAITING]
    def decoded(folder):
        with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
            folder / "INITIAL_STATE.npz", allow_pickle=False
        ) as initial:
            return initial["state"], {key: trace[key][:TICK] for key in trace.files}

    start, reference = decoded(folders[0])
    for folder in folders[1:]:
        initial, trace = decoded(folder)
        assert np.array_equal(start, initial) and set(trace) == set(reference)
        assert all(np.array_equal(reference[key], trace[key]) for key in reference)
    for name, count in (("CONTACTS.json.gz", TICK+1), ("SENSORS.json.gz", TICK//5+1)):
        expected = contents(folders[0] / name)[:count]
        assert all(contents(folder / name)[:count] == expected for folder in folders[1:])
    paths = [PARENT / label / "drive/DECISIONS.jsonl" for label in WAITING]
    holds = []
    for path in paths:
        with path.open() as stream:
            hold, = [r for r in map(json.loads, stream) if r.get("native") == TICK and r["kind"] == "hold"]
        holds.append(hold)
    assert all(hold == holds[0] for hold in (holds[2], holds[3]))
    return folders[0], holds[0]


def evaluate(base, manifest):
    planner = EXP / "v2281_strong_common_comparison/rpccr_planner.py"
    sys.path.insert(1, str(planner.parent))
    assert hashlib.sha256(planner.read_bytes()).hexdigest() == manifest[str(planner.relative_to(ROOT))]
    folder, expected = audit_common()
    pair = pair_module()
    static, capture, worker, environment = pair.modules()
    import policy

    driver, dense, fixed, _ = environment
    setup = base.read(folder / "SETUP.json")
    phase = base.read(folder.parent / "RESULT.json")["phase"]
    task = pair.public_task(pair.ZERO / phase / "TASK.json")
    vehicle, trace, _, _, commands, _ = worker.prefix.recorded_vehicle(folder, setup, dense)
    public = {name: setup[name] for name in pair.reference.PUBLIC_KEYS}
    comm = worker.committed
    actor = comm.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    history = []
    for tick in range(TICK + 1):
        if tick % 5 == 0:
            packet = vehicle.scan()
            actor.observe({key: packet[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")})
            estimate = actor.axis_gate.estimate
            if estimate is not None and tick % 50 == 0:
                cells = np.asarray(estimate["outer_state_cells"])
                history.append((packet["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
        if tick < TICK:
            row = commands[tick]
            vehicle.step(row[1], row[2], row[5])
    assert vehicle.count == packet["native_tick"] == TICK and pair.stopped(vehicle) and vehicle.maximum_ctrl_error == 0.
    assert np.linalg.norm(trace["qvel"][TICK-50:TICK, :2], axis=1).max() <= .03
    x, y, yaw, *_ = vehicle.body()
    path = np.asarray(task["signed_path"])
    rear = np.asarray([x, y]) - .30 * np.asarray([math.cos(yaw), math.sin(yaw)])
    cursor = min(int(np.argmin(np.linalg.norm(path[:, :2] - rear, axis=1))), len(path) - 2)
    route = {"goal_xy": task["goal_xy"], "goal_yaw": task["goal_yaw"], "path": path[cursor:, :3].tolist(), "cursor": cursor}
    route["leg"] = route["path"]
    stamp = packet["time"]
    origin = fixed.live_origin(vehicle, stamp)
    ages = np.arange(capture.DURATIONS[0] + pair.STOP + 1) * comm.shared.DT
    mode = expected["forecast"]
    bounds = comm.shared.hull(actor, history, stamp, ages, worker.periodic, policy.union_belief)[mode]
    field, gate = policy.Gate(public).footprint, fixed.ProductionGate(public)
    hold, _ = comm.zero_proof(gate, policy, field, origin, tuple(v[:pair.STOP + 1] for v in bounds))
    assert hold == expected["proof"] and hold["admitted"]
    truth = worker.exact.actor_at(setup["actor"], stamp + ages)
    gap = float(max(0., np.maximum(bounds[0] - truth, truth - bounds[1]).max()))
    assert gap <= 1e-7
    lookups = {}
    for label in WAITING:
        replies = PARENT / label / "drive/NATIVE_REPLIES.jsonl"
        with replies.open() as stream:
            row, = [r for r in map(json.loads, stream) if r["native"] == TICK]
        assert row["observation_sha256"] == capture.identity(packet) and row["route_index"] == cursor
        lookups[label] = row["response"]
    profiles = [{key: value for key, value in lookups[label]["profile"].items() if key != "elapsed_s"}
                for label in ("rp-ccr", "rp-ccr-axis")]
    assert profiles[0] == profiles[1]
    output = OUT / "drive"
    solve = static.live_query(driver, fixed, "MPPI", public, manifest, output / "SOLVER")
    new = []

    def query(plant, observation, leg, attempt):
        response = solve(plant, observation, leg)
        new.append({"attempt": attempt, "response": response})
        return response

    with (output / "CANDIDATES.jsonl").open("x", buffering=1) as stream:
        selected, classification, reason = capture.select(query, "MPPI", vehicle, route, packet, origin, bounds,
                                                           worker, fixed, policy, field, public, 24000, stream)
    assert 0 < len(new) <= 12
    base.record.save(output / "PROPOSALS.json", base.record.transport.encoded(new))
    return {"root_native": TICK, "root_brake": hold, "actor_coverage_gap_m": gap, "new_mppi_queries": len(new),
            "selected": selected[0] if selected is not None else None, "classification": classification, "reason": reason,
            "matched_original_reply_methods": list(lookups), "new_vehicle_steps": 0, "new_physical_replay_steps": 0}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, digest in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        output = OUT / "drive"
        output.mkdir()
        try:
            result = evaluate(base, manifest)
        except Exception as error:
            base.record.save(output / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0, "new_physical_replay_steps": 0,
            }))
            raise
        base.record.save(output / "RESULT.json", base.record.transport.encoded(result))


if __name__ == "__main__":
    main()
