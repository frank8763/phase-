"""Check the velocity-constrained estimator analytically and on the two A histories."""
import fcntl
import importlib.util
import itertools
import os
from pathlib import Path

import numpy as np

from tube import bounds

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2393_position_velocity_forecast"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def analytic_check(reference):
    past = np.linspace(-24., 0., 49)
    future = np.linspace(0., 55., 221)
    histories = 0
    for frequency, phase in itertools.product((.055, .065, .075), np.arange(4)*np.pi/2):
        amplitude = .9*min(.08/frequency, .005/frequency**2)
        y = -.7+amplitude*np.sin(frequency*past+phase)
        rate = amplitude*frequency*np.cos(frequency*past+phase)
        observations = np.column_stack((past, y-.06, y+.06, rate-.01, rate+.01))
        lo, hi = bounds(reference, observations, future)
        actual = -.7+amplitude*np.sin(frequency*future+phase)
        assert np.max(np.maximum(lo-actual, actual-hi)) <= 1e-8
        histories += 1
    return histories


def main():
    assert os.sched_getaffinity(0) == {2}
    modules = ROOT / "experiments"
    transfer = load("phase_v2393_old_transfer", modules / "v2392_a_dense_transfer_screen/screen.py")
    run = load("phase_v2393_dense_policy", modules / "v2390_dense_causal_prospective/run.py")
    exact = load("phase_v2393_exact_allocator", modules / "v2385_shifted_certificates_attribution/screen.py")
    reference = load("phase_v2393_interval_reference", modules / "v2361_crossing_periodic_constraint_tube/tube.py")
    proof = run.ref.read(OUT / "SOURCE_READBACK.json")
    assert all(run.online.branch.sha(ROOT / name) == digest for name, digest in proof["files"].items())
    old = ROOT / "runs/v2392_a_dense_transfer_screen/INPUTS.json"
    assert all(run.online.branch.sha(ROOT / name) == digest for name, digest in run.ref.read(old).items())
    observed_gate = run.Gate

    class VelocityHistory(observed_gate):
        def observe(self, scan):
            before = len(self.history)
            super().observe(scan)
            if len(self.history) > before:
                cells = np.asarray(self.estimate["outer_state_cells"])
                self.history[-1] = (*self.history[-1], float(cells[:, 2, 1].min()), float(cells[:, 3, 1].max()))

    run.Gate = VelocityHistory
    run.refined.bounds = lambda observations, future: bounds(reference, observations, future)
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        synthetic = analytic_check(reference)
        results = [transfer.check(run, exact, case) for case in transfer.CASES]
    run.online.branch.write(OUT / "drive/RESULT.json", {"analytic_histories_checked": synthetic, "cases": results,
        "selection_used_actor_truth": False, "new_physical_steps": 0, "new_formal_tasks": 0})


if __name__ == "__main__":
    main()
