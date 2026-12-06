"""Screen fresh common-route solvers on immutable measured endpoints."""
import hashlib
import importlib.util
import math
import os
import sys

import numpy as np

from dispatch import COMPARISON, EXP, OUT, PILOT, ROOT, load


def screen(base, pair, static, capture, worker, environment, policy, manifest, label):
    original = PILOT / label / "drive"
    outcome, setup = (base.read(original / name) for name in ("RESULT.json", "vehicle/SETUP.json"))
    task = pair.public_task(pair.ZERO / outcome["phase"] / "TASK.json")
    public = {name: setup[name] for name in pair.reference.PUBLIC_KEYS}
    driver, dense, fixed, _ = environment
    vehicle, trace, _, packets, commands, _ = worker.prefix.recorded_vehicle(original / "vehicle", setup, dense)
    assert len(commands) == outcome["physical_steps"] and outcome["stop_native"] == pair.STOP
    assert all(row[1:3] == [0., 0.] and row[5] is False for row in commands[-pair.STOP:])
    actor = worker.committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    history = []
    for tick in range(len(commands) + 1):
        if tick % 5 == 0:
            packet = vehicle.scan()
            actor.observe({key: packet[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")})
            estimate = actor.axis_gate.estimate
            if estimate is not None and tick % 50 == 0:
                cells = np.asarray(estimate["outer_state_cells"])
                history.append((packet["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
        if tick < len(commands):
            command = commands[tick]
            vehicle.step(command[1], command[2], command[5])
    assert vehicle.count == len(commands) and packet == packets[-1] and vehicle.maximum_ctrl_error == 0.
    assert pair.stopped(vehicle) and np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03

    x, y, yaw, *_ = vehicle.body()
    distance = math.dist((x, y), task["goal_xy"])
    assert abs(distance - outcome["terminal_distance_m"]) <= 1e-10
    path = np.asarray(task["signed_path"])
    assert np.all(path[:, 3] == 1.)
    rear = np.asarray([x, y]) - .30 * np.asarray([math.cos(yaw), math.sin(yaw)])
    cursor = min(int(np.argmin(np.linalg.norm(path[:, :2] - rear, axis=1))), len(path) - 2)
    leg = path[cursor:, :3].tolist()
    route = {"goal_xy": task["goal_xy"], "goal_yaw": task["goal_yaw"], "path": leg, "leg": leg, "cursor": cursor}
    stamp = packet["time"]
    root = fixed.live_origin(vehicle, stamp)
    ages = np.arange(capture.DURATIONS[0] + pair.STOP + 1) * worker.committed.shared.DT
    hulls = worker.committed.shared.hull(actor, history, stamp, ages, worker.periodic, policy.union_belief)
    full = next(key for key in ("periodic_history", "axis_cells", "public_strip") if hulls[key] is not None)
    axis = next(key for key in ("axis_cells", "public_strip") if hulls[key] is not None)
    field, gate = policy.Gate(public).footprint, fixed.ProductionGate(public)
    present = list(dict.fromkeys((full, axis)))
    holds = {key: worker.committed.zero_proof(gate, policy, field, root, tuple(bound[:pair.STOP + 1] for bound in hulls[key]))[0]
             for key in present}
    observations = {}
    cached_rpccr = []
    for method in ("RP-CCR", "RP-CCR-AXIS", "RPP", "DWA", "MPPI"):
        directory = OUT / label / method.lower()
        directory.mkdir(parents=True)
        variant = axis if method == "RP-CCR-AXIS" else full
        replies = []
        solve = (None if method == "RP-CCR-AXIS"
                 else static.live_query(driver, fixed, method, public, manifest, directory / "solver"))
        with (directory / "CANDIDATES.jsonl").open("x", buffering=1) as log:
            def query(plant, current, suffix, attempt):
                if method == "RP-CCR-AXIS":
                    response, = cached_rpccr
                    assert attempt == 0
                else:
                    response = solve(plant, current, suffix)
                replies.append(response)
                return response

            selected, classification, reason = capture.select(
                query, "RP-CCR" if method == "RP-CCR-AXIS" else method, vehicle, route, packet, root, hulls[variant],
                worker, fixed, policy, field, public, 24000, log)
        if method == "RP-CCR":
            assert len(replies) == 1
            cached_rpccr.extend(replies)
        base.record.save(directory / "PROPOSALS.json", base.record.transport.encoded({"observed_native": vehicle.count,
                         "reused_proposal": method == "RP-CCR-AXIS", "replies": replies}))
        observations[method] = {"forecast": variant, "new_queries": 0 if method == "RP-CCR-AXIS" else len(replies),
                                "selected": selected[0] if selected is not None else None,
                                "candidate_classification": classification, "reason": reason}
    truth = worker.exact.actor_at(setup["actor"], stamp + ages)
    gaps = {key: float(max(0., np.maximum(hulls[key][0] - truth, truth - hulls[key][1]).max())) for key in present}
    for row in observations.values():
        variant = row["forecast"]
        row["root_brake_admitted"] = holds[variant]["admitted"]
        row["actor_coverage_gap_m"] = gaps[variant]
        row["eligible"] = row["selected"] is not None and holds[variant]["admitted"] and gaps[variant] <= 1e-7
    return {"root_native": vehicle.count, "observation_sha256": capture.identity(packet), "route_cursor": cursor,
            "terminal_distance_m": distance, "standalone_brakes": holds, "methods": observations,
            "new_proposal_calls": sum(row["new_queries"] for row in observations.values())}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, digest in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        solver_dir = EXP / "v2281_strong_common_comparison"
        planner = solver_dir / "rpccr_planner.py"
        assert hashlib.sha256(planner.read_bytes()).hexdigest() == manifest[str(planner.relative_to(ROOT))]
        sys.path.insert(1, str(solver_dir))
        assert importlib.util.find_spec("rpccr_planner").origin == str(planner)
        path = EXP / COMPARISON.name
        previous = sys.modules["dispatch"]
        try:
            sys.modules["dispatch"] = load(path / "dispatch.py", "phase_v2758_north_pair_inputs")
            pair = load(path / "run.py", "phase_v2758_north_pair")
        finally:
            sys.modules["dispatch"] = previous
        static, capture, worker, environment = pair.modules()
        import policy

        label = "positive-rp-ccr"
        results = {label: screen(base, pair, static, capture, worker, environment, policy, manifest, label)}
        assert sys.modules["rpccr_planner"].__file__ == str(planner)
        drive = OUT / "drive"
        drive.mkdir()
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({"roots": results, "new_physical_steps": 0,
                         "new_proposal_calls": sum(row["new_proposal_calls"] for row in results.values()),
                         "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
