"""Check native forward proposals on two previously verified dynamic roots."""
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

from dispatch import EXP, GEOMETRY, MAP, OUT, PARENT, ROOT, ROOTS, load

STOP = 2200
DURATIONS = (800, 400, 160, 80, 5)


def scoped(folder, filename, name):
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(folder / "dispatch.py")
        return load(folder / filename, name)
    finally:
        sys.modules["dispatch"] = previous


def screen(base, phase, tick, worker, modules, qualifier, native, manifest):
    driver, dense, fixed, _ = modules
    committed = worker.committed
    scope = PARENT / f"{phase}-rp-ccr/drive/vehicle"
    setup = base.read(scope / "SETUP.json")
    task = base.read(GEOMETRY / "drive/RESULT.json")["phases"][phase]["forward_search"]["task"]
    public = worker.public_setup(setup)
    trace_view, trace, _, packets, commands, _ = worker.prefix.recorded_vehicle(scope, setup, dense)
    assert len(commands) == tick
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[-STOP:])
    for row in commands:
        if trace_view.count % 5 == 0:
            trace_view.scan()
        trace_view.step(row[1], row[2], row[5])
    packet = trace_view.scan()
    assert packet == packets[-1] and packet["time"] == trace["time"][-1]
    assert trace_view.count == tick and trace_view.maximum_ctrl_error == 0.
    assert np.linalg.norm(trace_view.d.qvel[:2]) <= .003 and np.max(abs(trace_view.adapter.last[2:])) <= 1e-10

    import policy

    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    _, history, fault = committed.control.geometry_screen.phase_history(actor, trace_view.sensor_rows)
    assert fault is None
    epoch = packet["time"]
    ages = np.arange(DURATIONS[0] + STOP + 1) * committed.shared.DT
    bounds = committed.shared.hull(actor, history, epoch, ages, worker.periodic, policy.union_belief)["periodic_history"]
    assert bounds is not None
    lower, upper = bounds
    root = fixed.live_origin(trace_view, epoch)
    field = policy.Gate(public).footprint
    hold, _ = committed.zero_proof(fixed.ProductionGate(public), policy, field, root,
                                   (lower[:STOP + 1], upper[:STOP + 1]))
    assert hold["admitted"]
    distance = math.dist(trace_view.body()[:2], task["goal_xy"])
    costs = base.read(MAP / "drive/RESULT.json")["frontends"][phase]
    folder = OUT / "solvers" / phase
    folder.mkdir(parents=True)
    # RP-CCR writes its native profile evidence beneath the new experiment.
    input_dir = folder / "inputs"
    input_dir.mkdir()
    (input_dir / "SETUP.json").write_text(json.dumps(public, sort_keys=True) + "\n")
    view = native.ControllerView(trace_view, packet, input_dir)
    route = {**task, "leg": task["path"]}
    outcomes = {}
    for name in ("RP-CCR", "RPP", "DWA", "MPPI"):
        record = {"attempts": [], "selected": None}
        outcomes[name] = record
        for attempt in range(12 if name == "MPPI" else 1):
            began = time.monotonic()
            try:
                if name == "RPP":
                    response = qualifier.rpp(driver, view, route, manifest, folder)
                elif name == "DWA":
                    response = qualifier.dwa(driver, view, route, manifest, True)
                elif name == "MPPI":
                    response = qualifier.mppi(driver, view, route, manifest, folder)
                else:
                    response = qualifier.rpccr(driver, view, route, manifest, folder)
            except RuntimeError as error:
                response = {"status": None, "command": None, "error": str(error)}
            trial = {"attempt": attempt, "elapsed_s": time.monotonic() - began, "native": response, "durations": []}
            record["attempts"].append(trial)
            if name in costs and "costmap_sha256" in response:
                assert response["costmap_sha256"] == costs[name]["correct_costmap_sha256"]
            pair = response.get("command")
            if (response.get("status") != 0 or not pair or not all(map(math.isfinite, pair)) or
                not (.005 <= pair[0] <= .10000001 and abs(pair[1]) <= pair[0] / 1.32 + 1e-8)):
                continue
            speed = min(.1, pair[0])
            pair = [speed, float(np.clip(pair[1], -speed / 1.32, speed / 1.32))]
            for duration in DURATIONS:
                proposals = np.vstack((np.broadcast_to(pair, (duration, 2)), np.zeros((STOP, 2))))
                span = len(proposals) + 1
                proof, _, predicted = committed.sequence_proof(fixed, worker.exact, public, policy, field,
                                                                root, (lower[:span], upper[:span]), proposals)
                displacement = distance - math.dist(predicted[-1, :2], task["goal_xy"])
                trial["durations"].append({"motion_native": duration, "proof": proof,
                                           "goal_progress_m": displacement})
                if proof["admitted"] and displacement >= .005 and record["selected"] is None:
                    record["selected"] = {"attempt": attempt, "command": pair, "motion_native": duration,
                                          "goal_progress_m": displacement, "proof": proof}
            if record["selected"] is not None:
                break
    truth = worker.exact.actor_at(setup["actor"], epoch + ages)
    max_gap = float(np.maximum(0., np.maximum(lower - truth, truth - upper)).max())
    assert max_gap <= 1e-7
    return {"root_native": tick, "measured_body": list(view.body()), "goal_distance_m": distance,
            "causal_actor_coverage_gap_m": max_gap, "standalone_brake": hold, "methods": outcomes}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for file, sha in manifest.items():
            assert hashlib.sha256((ROOT / file).read_bytes()).hexdigest() == sha, file
        qualifier = scoped(EXP / "v2644_staggered_signed_native_entry", "run.py", "v2664_frozen_native_methods")
        qualifier.GRID = MAP
        native = scoped(EXP / "v2469_dynamic_native_proposal_binding", "run.py", "v2664_native_view")
        common = load(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py")
        worker = common.bind_worker()
        modules = worker.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        outcomes = {phase: screen(base, phase, tick, worker, modules, qualifier, native, manifest)
                    for phase, tick in ROOTS.items()}
        drive = OUT / "drive"
        drive.mkdir()
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({
            "completed": True, "phases": outcomes, "new_physical_steps": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
