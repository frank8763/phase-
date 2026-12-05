"""Compare both periodic forecasters on the already frozen time and length experiment."""
import fcntl
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2387_shifted_periodic_forecasts"
PRIOR = ROOT / "runs/v2386_shifted_time_length_screen"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(run, grid, exact, case, old, refined):
    runs = run.online.branch
    evaluate = runs.certificate
    base_gate = run.Gate
    actor = run.ref.read(run.OUT / case / run.KEY / "SHORT/drive/vehicle/SETUP.json")["actor"]
    alternatives = {}

    class PeriodicHistory(base_gate):
        def __init__(self, setup):
            super().__init__(setup)
            self.history = []

        def observe(self, scan):
            super().observe(scan)
            if self.estimate is not None and scan["native_tick"] % 250 == 0:
                cells = np.asarray(self.estimate["outer_state_cells"])
                self.history.append((scan["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))

    def certificate_with_alternatives(gate, origin, clock):
        result, states, lo, hi = evaluate(gate, origin, clock)
        times = clock + .01*np.arange(len(states))
        envelope = {}
        for name, method in (("declared_periodic", runs.screen.periodic.bounds), ("refined_periodic", refined.bounds)):
            interval = method(gate.history[-16:], times)
            if interval is None:
                envelope[name] = {"available": False}
                continue
            lower, upper = lo.min(axis=1), hi.max(axis=1)
            lower[:, 1] = np.maximum(lower[:, 1], interval[0])
            upper[:, 1] = np.minimum(upper[:, 1], interval[1])
            if np.any(lower > upper):
                envelope[name] = {"available": False}
                continue
            lower, upper = lower[:, None, :], upper[:, None, :]
            clearance = runs.screen.GEOMETRY.dynamic_lower(runs.screen.motion_tracker, gate.footprint, states[:, :3], lower, upper)
            actor_lower = float(clearance.min()-.002)
            admitted = bool(result["legal_and_settled"] and min(actor_lower, result["static_m"]) >= result["floor_m"])
            truth = exact.actor_at(actor, times)
            over = np.maximum(lower-truth[:, None], truth[:, None]-upper)
            excess = max(0., float(np.max(over)))
            envelope[name] = {"available": True, "actor_lower_m": actor_lower, "causal_action_admitted": admitted,
                              "offline_actor_coverage_excess_m": excess}
        alternatives[gate.last_tick, result["pulse_native"]] = envelope
        return result, states, lo, hi

    run.Gate = PeriodicHistory
    runs.certificate = certificate_with_alternatives
    try:
        current = grid.check(run, exact, case)
    finally:
        runs.certificate = evaluate
        run.Gate = base_gate
    assert json.loads(json.dumps(current)) == old
    for row in current["attempts"]:
        row["periodic_forecasts"] = alternatives[row["native_tick"], row["pulse_native"]]
    return current


def main():
    assert os.sched_getaffinity(0) == {2}
    run = load("phase_v2387_controller", ROOT / "experiments/v2382_shifted_crossing_pairs/run.py")
    grid = load("phase_v2387_registered_grid", ROOT / "experiments/v2386_shifted_time_length_screen/screen.py")
    exact = load("phase_v2387_exact_allocator", ROOT / "experiments/v2385_shifted_certificates_attribution/screen.py")
    refined = load("phase_v2387_refined_tube", ROOT / "experiments/v2361_crossing_periodic_constraint_tube/tube.py")
    proof = run.ref.read(OUT / "SOURCE_READBACK.json")
    assert all(run.online.branch.sha(ROOT / name) == digest for name, digest in proof["files"].items())
    raw = run.ref.read(PRIOR / "INPUTS.json")
    assert all(run.online.branch.sha(ROOT / name) == digest for name, digest in raw.items())
    old = run.ref.read(PRIOR / "drive/RESULT.json")["cases"]
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = [check(run, grid, exact, case, item, refined) for case, item in zip(run.CASES, old, strict=True)]
    run.online.branch.write(OUT / "drive/RESULT.json", {"cases": result, "conditional_on_declared_oscillatory_motion": True,
                      "same_original_certificates": True, "new_physical_steps": 0, "new_formal_tasks": 0})


if __name__ == "__main__":
    main()
