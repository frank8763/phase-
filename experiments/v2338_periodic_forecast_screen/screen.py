"""Test the periodic outer model on the same two measured reference histories."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np

from periodic import bounds, SAMPLE_PERIOD_S

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2338_periodic_forecast_screen"
sys.path.insert(0, str(ROOT / "experiments/v2337_dynamic_reference_certificates"))
import screen as reference
from adaptive import TIMES


class PeriodicGate(reference.GATES["RP-CCR-AXIS"]):
    def __init__(self, setup):
        super().__init__(setup)
        self.samples = []
        self.screened = []

    def observe(self, scan):
        super().observe(scan)
        if self.estimate is None:
            return
        tick = scan["native_tick"]
        if tick % round(SAMPLE_PERIOD_S / .01):
            return
        cells = np.asarray(self.estimate["outer_state_cells"])
        self.samples.append((scan["time"], float(cells[:, 0, 1].min()), float(cells[:, 1, 1].max())))

    def bundle(self):
        old = super().bundle()
        if old is None:
            self.screened.append((None, None, None, False))
            return old
        base_time = old["tracked_at_s"]
        # Keep a fixed number of evenly spaced observations for this exact screen.
        # Resetting the fit uses only the actual retained observations.
        interval = bounds(self.samples[-16:], base_time + TIMES)
        if interval is not None:
            lo, hi = old["lo"].min(axis=1), old["hi"].max(axis=1)
            lo[:, 1] = np.maximum(lo[:, 1], interval[0])
            hi[:, 1] = np.minimum(hi[:, 1], interval[1])
            if np.all(lo <= hi):
                self.screened.append((base_time, lo[:, None, :], hi[:, None, :], True))
                return {**old, "lo": lo[:, None, :], "hi": hi[:, None, :]}
        self.screened.append((base_time, old["lo"], old["hi"], False))
        return old


def sample(batch):
    used = []

    def gate(setup):
        instance = PeriodicGate(setup)
        used.append(instance)
        return instance

    reference.GATES = {"PERIODIC-RP-CCR": gate}
    value = reference.sample(batch)
    setup = reference.read(ROOT / "runs" / batch / "visible_crossing_B/REFERENCE/drive/vehicle/SETUP.json")
    actor = setup["actor"]  # Only audit the already produced forecasts.
    assert len(used) == 1
    for row, (at, lo, hi, changed) in zip(value["certified_samples"], used[0].screened, strict=True):
        row["periodic_model_used"] = changed
        if at is None:
            row["actor_coverage_excess_m"] = None
            continue
        angle = actor["omega_rad_s"]*(at+TIMES) + actor["phase_rad"]
        truth = np.asarray(actor["anchor_xy"]) + (
            actor["amplitude_m"]*np.sin(angle))[:, None] * np.asarray(actor["axis_xy"])
        violation = np.min(np.max(np.maximum(lo-truth[:, None], truth[:, None]-hi), axis=2), axis=1)
        row["actor_coverage_excess_m"] = max(0., float(violation.max()))
    return value


def main():
    assert os.sched_getaffinity(0) == {2}
    proof = reference.read(OUT / "SOURCE_READBACK.json")
    for name, expected in proof["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        phases = {phase: sample(batch) for phase, batch in reference.SCOPES.items()}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"new_physical_steps": 0, "full_stop_ticks": reference.STOP,
                   "reference_certificates": phases}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
