"""Measure clearance sensitivity to horizontal and vertical actor information."""
import fcntl
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2388_shifted_axis_attribution"
PRIOR = ROOT / "runs/v2386_shifted_time_length_screen"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def coordinate_limit(gate, screen, poses, lo, hi, truth, axis):
    valid = (lo[:, :, axis]-1e-10 <= truth[:, None, axis]) & (truth[:, None, axis] <= hi[:, :, axis]+1e-10)
    assert np.all(valid.any(axis=1))
    ticks, cells = np.nonzero(valid)
    lower, upper = lo[ticks, cells].copy(), hi[ticks, cells].copy()
    lower[:, axis] = upper[:, axis] = truth[ticks, axis]
    values = screen.motion_tracker.paired_rectangle_clearance(gate.footprint, poses[ticks], (lower+upper)*.5, (upper-lower)*.5)
    return float(values.min()-.002)


def check(run, grid, exact, case, old):
    branch = run.online.branch
    actor = run.ref.read(run.OUT / case / run.KEY / "SHORT/drive/vehicle/SETUP.json")["actor"]
    original = branch.certificate
    diagnostic = {}

    def evaluate(gate, origin, stamp):
        certificate, states, lo, hi = original(gate, origin, stamp)
        truth = exact.actor_at(actor, stamp + .01*np.arange(len(states)))
        xy = branch.screen.motion_tracker.paired_rectangle_clearance(gate.footprint, states[:, :3], truth, np.zeros_like(truth))
        diagnostic[gate.last_tick, certificate["pulse_native"]] = {
            "oracle_fixed_x_only_m": coordinate_limit(gate, branch.screen, states[:, :3], lo, hi, truth, 0),
            "oracle_future_y_only_m": coordinate_limit(gate, branch.screen, states[:, :3], lo, hi, truth, 1),
            "oracle_both_coordinates_m": float(xy.min()-.002),
        }
        return certificate, states, lo, hi

    branch.certificate = evaluate
    try:
        current = grid.check(run, exact, case)
    finally:
        branch.certificate = original
    assert json.loads(json.dumps(current)) == old
    for item in current["attempts"]:
        item["offline_coordinate_attribution"] = diagnostic[item["native_tick"], item["pulse_native"]]
    return current


def main():
    assert os.sched_getaffinity(0) == {2}
    modules = ROOT / "experiments"
    run = load("phase_v2388_controller", modules / "v2382_shifted_crossing_pairs/run.py")
    grid = load("phase_v2388_registered_grid", modules / "v2386_shifted_time_length_screen/screen.py")
    exact = load("phase_v2388_exact_allocator", modules / "v2385_shifted_certificates_attribution/screen.py")
    proof = run.ref.read(OUT / "SOURCE_READBACK.json")
    assert all(run.online.branch.sha(ROOT / name) == digest for name, digest in proof["files"].items())
    assert all(run.online.branch.sha(ROOT / name) == digest for name, digest in run.ref.read(PRIOR / "INPUTS.json").items())
    old = run.ref.read(PRIOR / "drive/RESULT.json")["cases"]
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        output = [check(run, grid, exact, case, item) for case, item in zip(run.CASES, old, strict=True)]
    run.online.branch.write(OUT / "drive/RESULT.json", {"cases": output, "actor_truth_offline_only": True,
                      "identical_original_certificates": True, "new_physical_steps": 0, "new_formal_tasks": 0})


if __name__ == "__main__":
    main()
