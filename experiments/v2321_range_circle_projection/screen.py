"""Contract the crossing-axis interval with necessary circle-hit geometry."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2321_range_circle_projection"
SCOPE = ROOT / "runs/v2318_reacquire_entry/visible_crossing_B/REFERENCE/drive"
V2320 = ROOT / "runs/v2320_range_quantized_crossing/RESULT.json"
sys.path.insert(0, str(ROOT / "experiments/v2315_adaptive_crossing"))
from adaptive import SCORER, TIMES, envelope, load, motion_tracker, union_belief

PRIOR = load("v2320_range_lattice", ROOT / "experiments/v2320_range_quantized_crossing/screen.py")
SLACK = .00002


class ProjectedGate(PRIOR.QuantizedGate):
    def observe(self, scan):
        previous = super().observe(scan)
        if self.estimate is None:
            return previous
        source = SCORER.measured_rays(scan)
        interval_lower, interval_upper = previous
        ylo = self.estimate["position_lower"][1]
        yhi = self.estimate["position_upper"][1]
        xlo, xhi = self.x_interval
        radius = motion_tracker.RADIUS + SLACK
        for ray, dmin, dmax in zip(source, interval_lower, interval_upper):
            if dmax >= motion_tracker.known_sample(ray, self.rect, self.circ) - motion_tracker.EPS:
                continue
            candidates = PRIOR.GRID[(PRIOR.GRID >= dmin-SLACK) & (PRIOR.GRID <= dmax+SLACK)]
            origin = np.asarray(ray[:2], dtype=np.float32)
            direction = np.asarray(ray[2:4], dtype=np.float32)
            points = (origin + candidates.astype(np.float32)[:, None] * direction).astype(float)
            dy = np.maximum(0., np.maximum(ylo-points[:, 1], points[:, 1]-yhi))
            compatible = dy <= radius
            assert np.any(compatible), "INCONSISTENT_DISCRETE_CIRCLE_Y_RANGE"
            span = np.sqrt(np.maximum(0., radius**2-dy[compatible]**2))
            x = points[compatible, 0]
            xlo = max(xlo, float((x-span).min()) - SLACK)
            xhi = min(xhi, float((x+span).max()) + SLACK)
        assert xlo <= xhi, "NO_COMPATIBLE_FIXED_X_AFTER_PROJECTION"
        self.x_interval = (xlo, xhi)
        cells = np.asarray(self.estimate["outer_state_cells"], dtype=float)
        cells[:, 0, 0] = np.maximum(cells[:, 0, 0], xlo)
        cells[:, 1, 0] = np.minimum(cells[:, 1, 0], xhi)
        cells = cells[cells[:, 0, 0] <= cells[:, 1, 0]]
        assert len(cells), "NO_FIXED_X_CELLS_AFTER_CIRCLE_PROJECTION"
        self.estimate["outer_state_cells"] = cells.tolist()
        return previous


def read(path):
    return json.loads(path.read_text())


def main():
    assert os.sched_getaffinity(0) == {2}
    baseline = {x["native_tick"]: x for x in read(V2320)["findings"]}
    scope = read(SCOPE / "vehicle/SETUP.json")
    gate = ProjectedGate(scope)
    actor = scope["actor"]
    saved = {row["native_tick"]: row for row in (
        json.loads(line) for line in (SCOPE / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()
    ) if row["native_tick"] in baseline}
    findings = []
    bad_x = 0
    rejected = None
    measured = 0
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for frame in SCORER.load_scans(SCOPE / "vehicle/SENSORS.json.gz"):
            tick = frame["native_tick"]
            if tick > max(baseline):
                break
            try:
                gate.observe(frame)
            except (AssertionError, RuntimeError) as error:
                rejected = {"native_tick": tick, "cause": str(error)}
                break
            measured += 1
            if gate.x_interval is not None:
                lower, upper = gate.x_interval
                bad_x += int(not lower-1e-7 <= actor["anchor_xy"][0] <= upper+1e-7)
            if tick not in baseline:
                continue
            f = gate.bundle()
            lo, hi = envelope(union_belief, gate.estimate, True)
            phase = actor["omega_rad_s"]*(frame["time"]+TIMES) + actor["phase_rad"]
            truth = np.asarray(actor["anchor_xy"]) + (
                actor["amplitude_m"]*np.sin(phase))[:, None]*np.asarray(actor["axis_xy"])
            error = float(np.max(np.min(np.max(np.maximum(lo-truth[:, None], truth[:, None]-hi), axis=2), axis=1)))
            stop, _ = gate.try_pulse(saved[tick]["origin"], 0, f)
            move, _ = gate.try_pulse(saved[tick]["origin"], 5, f)
            findings.append({"native_tick": tick, "x_interval_m": gate.x_interval,
                             "original_lattice_forward_m": baseline[tick]["by_sensor_envelope"]["range_lattice"]["forward_minimum_m"],
                             "full_envelope_truth_excess_m": error,
                             "hold_minimum_m": stop["minimum_raw_m"], "hold_admitted": stop["admitted"],
                             "forward_minimum_m": move["minimum_raw_m"], "forward_admitted": move["admitted"]})
    result = {"physical_steps": 0, "formal_task": False, "measured_frames": measured,
              "x_coverage_failures": bad_x, "projection_rejection": rejected,
              "v2320_result_sha256": hashlib.sha256(V2320.read_bytes()).hexdigest(),
              "findings": findings}
    with (OUT / "RESULT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(result)


if __name__ == "__main__":
    main()
