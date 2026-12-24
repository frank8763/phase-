"""Check measured range-lattice contraction on the blocked recovery frames."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2320_range_quantized_crossing"
SCOPE = ROOT / "runs/v2318_reacquire_entry/visible_crossing_B/REFERENCE/drive"
DIAGNOSIS = ROOT / "runs/v2319_reacquire_set_diagnosis/RESULT.json"
sys.path.insert(0, str(ROOT / "experiments/v2315_adaptive_crossing"))
from adaptive import AdaptiveGate, SCORER, TIMES, envelope, motion_tracker, union_belief

GRID = np.r_[np.arange(38)*.08, 3.]
ROUNDING = .00002


def read(path):
    return json.loads(path.read_text())


class QuantizedGate(AdaptiveGate):
    def observe(self, scan):
        rays = SCORER.measured_rays(scan)
        intervals = self.trim(rays)
        if self.tracker.bounds is None and not motion_tracker.capsule_constraints(rays, self.rect, self.circ)[2]:
            return intervals
        _, self.estimate = self.tracker.update_rays(rays, self.rect, self.circ, scan["time"])
        cells = np.asarray(self.estimate["outer_state_cells"], dtype=float)
        cells = cells[(cells[:, 2, 0] <= 0) & (cells[:, 3, 0] >= 0)]
        assert len(cells), "NO_FIXED_X_VELOCITY_CELL"
        xlo, xhi = float(cells[:, 0, 0].min()), float(cells[:, 1, 0].max())
        if self.x_interval is not None:
            xlo = max(xlo, self.x_interval[0])
            xhi = min(xhi, self.x_interval[1])
        assert xlo <= xhi, "FIXED_X_HISTORY_EMPTY"
        self.x_interval = (xlo, xhi)
        cells[:, 0, 0] = np.maximum(cells[:, 0, 0], xlo)
        cells[:, 1, 0] = np.minimum(cells[:, 1, 0], xhi)
        cells = cells[cells[:, 0, 0] <= cells[:, 1, 0]]
        assert len(cells), "NO_FIXED_X_CELL_AFTER_HISTORY"
        self.estimate["outer_state_cells"] = cells.tolist()
        return intervals

    def trim(self, rays):
        widths = rays[:, 5] + ROUNDING
        lower, upper = rays[:, 4]-widths, rays[:, 4]+widths
        feasible = (lower[:, None] <= GRID[None, :]) & (GRID[None, :] <= upper[:, None])
        self.grid_misses += int(np.count_nonzero(~feasible.any(axis=1)))
        for i, possible in enumerate(feasible):
            if possible.any():
                lower[i], upper[i] = min(GRID[possible])-ROUNDING, max(GRID[possible])+ROUNDING
        rays[:, 4] = (lower+upper)*.5
        rays[:, 5] = (upper-lower)*.5
        return lower, upper

    def __init__(self, setup):
        super().__init__(setup)
        self.grid_misses = 0


def main():
    assert os.sched_getaffinity(0) == {2}
    diagnosis = read(DIAGNOSIS)
    fixed = {row["native_tick"]: row for row in diagnosis["findings"]}
    assert len(fixed) == 2
    known = read(SCOPE / "vehicle/SETUP.json")
    actor = known["actor"]
    gates = {"unchanged": AdaptiveGate(known), "range_lattice": QuantizedGate(known)}
    saved = {row["native_tick"]: row for row in (
        json.loads(line) for line in (SCOPE / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()
    ) if row["native_tick"] in fixed}
    frames = SCORER.load_scans(SCOPE / "vehicle/SENSORS.json.gz")
    captures = 0
    pointwise_range_exclusions = 0
    estimates = 0
    x_coverage_failures = {"unchanged": 0, "range_lattice": 0}
    findings = []
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for frame in frames:
            tick = frame["native_tick"]
            if tick > max(fixed):
                break
            gates["unchanged"].observe(frame)
            lower, upper = gates["range_lattice"].observe(frame)
            noisy = np.asarray(frame["ranges"])
            saturated = (noisy <= .05) | (noisy >= 3. - .06 - 1e-5)
            # Uncorrupted ranges only audit the public measurement model.
            clean = np.asarray(frame["raw_lidar"])[~saturated] * 3.
            assert len(clean) == len(lower)
            pointwise_range_exclusions += int(np.count_nonzero((clean < lower-1e-7) | (clean > upper+1e-7)))
            captures += len(clean)
            estimates += 1
            for label, gate in gates.items():
                if gate.x_interval is not None:
                    xlo, xhi = gate.x_interval
                    x_coverage_failures[label] += int(not xlo-1e-7 <= actor["anchor_xy"][0] <= xhi+1e-7)
            if tick not in fixed:
                continue
            entry = {"native_tick": tick, "by_sensor_envelope": {}}
            phase = actor["omega_rad_s"]*(frame["time"]+TIMES) + actor["phase_rad"]
            truth = np.asarray(actor["anchor_xy"]) + (
                actor["amplitude_m"]*np.sin(phase))[:, None]*np.asarray(actor["axis_xy"])
            for label, gate in gates.items():
                f = gate.bundle()
                lo, hi = envelope(union_belief, gate.estimate, True)
                excess = float(np.max(np.min(np.max(np.maximum(lo-truth[:, None], truth[:, None]-hi), axis=2), axis=1)))
                stop, _ = gate.try_pulse(saved[tick]["origin"], 0, f)
                move, _ = gate.try_pulse(saved[tick]["origin"], 5, f)
                result = {"persistent_x_m": gate.x_interval, "full_tube_evaluator_excess_m": excess,
                          "hold_minimum_m": stop["minimum_raw_m"], "forward_minimum_m": move["minimum_raw_m"],
                          "hold_admitted": stop["admitted"], "forward_admitted": move["admitted"]}
                if label == "unchanged":
                    assert abs(fixed[tick]["cases"]["0"]["online"]["clearance_lower_m"] - result["hold_minimum_m"]) <= 1e-10
                    assert abs(fixed[tick]["cases"]["5"]["online"]["clearance_lower_m"] - result["forward_minimum_m"]) <= 1e-10
                entry["by_sensor_envelope"][label] = result
            findings.append(entry)
    assert len(findings) == 2
    inputs = (DIAGNOSIS, SCOPE / "CAUSAL_DECISIONS.jsonl", SCOPE / "vehicle/SENSORS.json.gz", SCOPE / "vehicle/SETUP.json")
    result = {"physical_steps": 0, "formal_task": False, "causal_measurement_frames": estimates,
              "uncorrupted_sample_audit_rays": captures,
              "quantized_interval_exclusion_count": pointwise_range_exclusions,
              "empty_grid_interval_count": gates["range_lattice"].grid_misses,
              "x_track_coverage_failures": x_coverage_failures, "findings": findings,
              "input_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}}
    with (OUT / "RESULT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(result)


if __name__ == "__main__":
    main()
