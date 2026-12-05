"""Apply the refined periodic model to a denser history of actual past scans."""
import fcntl
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2389_shifted_dense_observation"
PRIOR = ROOT / "runs/v2386_shifted_time_length_screen"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(run, grid, evaluator, refined, case, old):
    branch = run.online.branch
    base_gate = run.Gate
    standard = branch.certificate
    actor = run.ref.read(run.OUT / case / run.KEY / "SHORT/drive/vehicle/SETUP.json")["actor"]
    measured = {}

    class DenserHistory(base_gate):
        def __init__(self, setup):
            super().__init__(setup)
            self.history = []

        def observe(self, scan):
            super().observe(scan)
            if self.estimate is not None and scan["native_tick"] % 50 == 0:
                cells = np.asarray(self.estimate["outer_state_cells"])
                self.history.append((scan["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))

    def compare(gate, origin, clock):
        result, states, lo, hi = standard(gate, origin, clock)
        key = gate.last_tick, result["pulse_native"]
        time = clock+.01*np.arange(len(states))
        observations = [row for row in gate.history if row[0] >= clock-40.]
        interval = refined.bounds(observations, time) if len(observations) >= 3 else None
        measured[key] = {"available": False, "past_observations": len(observations)}
        if interval is not None:
            lower, upper = lo.min(axis=1), hi.max(axis=1)
            lower[:, 1] = np.maximum(lower[:, 1], interval[0])
            upper[:, 1] = np.minimum(upper[:, 1], interval[1])
            if np.all(lower <= upper):
                lower, upper = lower[:, None, :], upper[:, None, :]
                clearance = branch.screen.GEOMETRY.dynamic_lower(branch.screen.motion_tracker, gate.footprint, states[:, :3], lower, upper)
                lower_actor = float(clearance.min()-.002)
                admitted = bool(result["legal_and_settled"] and min(lower_actor, result["static_m"]) >= result["floor_m"])
                truth = evaluator.actor_at(actor, time)
                excess = max(0., float(np.max(np.maximum(lower-truth[:, None], truth[:, None]-upper))))
                measured[key] = {"available": True, "past_observations": len(observations), "causal_actor_lower_m": lower_actor,
                                 "causal_action_admitted": admitted, "offline_actor_coverage_excess_m": excess}
        return result, states, lo, hi

    run.Gate = DenserHistory
    branch.certificate = compare
    try:
        result = grid.check(run, evaluator, case)
    finally:
        branch.certificate, run.Gate = standard, base_gate
    assert json.loads(json.dumps(result)) == old
    for row in result["attempts"]:
        row["dense_causal_forecast"] = measured[row["native_tick"], row["pulse_native"]]
    return result


def main():
    assert os.sched_getaffinity(0) == {2}
    modules = ROOT / "experiments"
    run = load("phase_v2389_controller", modules / "v2382_shifted_crossing_pairs/run.py")
    grid = load("phase_v2389_grid", modules / "v2386_shifted_time_length_screen/screen.py")
    exact = load("phase_v2389_allocator", modules / "v2385_shifted_certificates_attribution/screen.py")
    refined = load("phase_v2389_periodic", modules / "v2361_crossing_periodic_constraint_tube/tube.py")
    proof = run.ref.read(OUT / "SOURCE_READBACK.json")
    assert all(run.online.branch.sha(ROOT / name) == digest for name, digest in proof["files"].items())
    assert all(run.online.branch.sha(ROOT / name) == digest for name, digest in run.ref.read(PRIOR / "INPUTS.json").items())
    old = run.ref.read(PRIOR / "drive/RESULT.json")["cases"]
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = [check(run, grid, exact, refined, case, value) for case, value in zip(run.CASES, old, strict=True)]
    run.online.branch.write(OUT / "drive/RESULT.json", {"cases": result, "history_interval_native": 50,
        "all_broad_certificates_exact": True, "new_physical_steps": 0, "new_formal_tasks": 0})


if __name__ == "__main__":
    main()
