"""Attribute the final supported-stop certificate gap on two frozen frames."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2319_reacquire_set_diagnosis"
SCOPE = ROOT / "runs/v2318_reacquire_entry/visible_crossing_B/REFERENCE/drive"
CLOSURE = ROOT / "runs/phase-v2318-causal-reacquire-crossing-b-20261205-transport/REMOTE_CLOSURE.json"
sys.path.insert(0, str(ROOT / "experiments/v2315_adaptive_crossing"))
from adaptive import AdaptiveGate, BASE, GEOMETRY, KERNEL, PRODUCTION, SCORER, TIMES, motion_tracker, pose_values, predict


def read(path):
    return json.loads(path.read_text())


def main():
    assert os.sched_getaffinity(0) == {2}
    assert read(CLOSURE)["verified_members"] > 0
    result = read(SCOPE / "RESULT.json")
    assert not result["development_pose_arrival"] and result["termination"] == "RESERVED_STOP_EXHAUSTED"
    assert read(SCOPE / "TRAJECTORY_AUDIT.json")["passed"]
    rows = [json.loads(line) for line in (SCOPE / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()]
    final = [row for row in rows if row["recovery_origin_after"] == result["normal_native"]
             and row["measured_settled"] and row["forecast"] is not None]
    assert len(final) >= 2
    anchors = {row["native_tick"]: row for row in (final[0], final[-1])}
    setup = read(SCOPE / "vehicle/SETUP.json")
    actor = setup["actor"]
    assert actor["axis_xy"] == [0., 1.]
    anchor = np.asarray(actor["anchor_xy"])
    gate = AdaptiveGate(setup)
    scanned = SCORER.load_scans(SCOPE / "vehicle/SENSORS.json.gz")
    findings = []
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for frame in scanned:
            tick = frame["native_tick"]
            if tick > max(anchors):
                break
            gate.observe(frame)
            if tick not in anchors:
                continue
            row = anchors[tick]
            forecast = gate.bundle()
            assert forecast["outer_cells_sha256"] == row["forecast"]["outer_cells_sha256"]
            truth = anchor + (actor["amplitude_m"] * np.sin(
                (frame["time"]+TIMES)*actor["omega_rad_s"]+actor["phase_rad"])
            )[:, None]*np.asarray(actor["axis_xy"])
            lo, hi = forecast["lo"], forecast["hi"]
            violation = float(np.max(np.min(np.max(np.maximum(lo-truth[:, None],
                                                               truth[:, None]-hi), axis=2), axis=1)))
            trials = {}
            for pulse in (0, 5):
                states, _, legal = predict(KERNEL, lambda s: BASE.Metadata.make(PRODUCTION.Adapter, s),
                                           gate.setup, row["origin"], pulse)
                static = pose_values(gate.footprint, states[:, :3])
                cases = {}
                for label, strip in (("online", ()), ("evaluator_only_true_x", (0,)),
                                     ("evaluator_only_true_y", (1,)), ("evaluator_only_true_xy", (0, 1))):
                    after_lo, after_hi = lo.copy(), hi.copy()
                    for coordinate in strip:
                        after_lo[:, :, coordinate] = truth[:, coordinate, None]
                        after_hi[:, :, coordinate] = truth[:, coordinate, None]
                    dynamic = GEOMETRY.dynamic_lower(
                        motion_tracker, gate.footprint, states[:, :3], after_lo, after_hi)
                    values = np.minimum(static, dynamic)-.002
                    i = int(values.argmin())
                    cases[label] = {"clearance_lower_m": float(values[i]),
                                    "worst_future_s": float(TIMES[i]),
                                    "passes_original_floor": bool(legal and values[i] >= KERNEL.REQUIRED)}
                expected = row["hold"] if pulse == 0 else next(
                    (item for item in row["attempts"] if item["native"] == pulse), None)
                if expected is not None:
                    assert abs(cases["online"]["clearance_lower_m"]-expected["minimum_raw_m"]) <= 1e-10
                trials[str(pulse)] = cases
            findings.append({"native_tick": tick, "time_s": frame["time"], "observer_x_interval": gate.x_interval,
                             "causal_tube_evaluator_excess_m": violation, "cases": trials})
    assert len(findings) == 2
    paths = [CLOSURE, SCOPE / "CAUSAL_DECISIONS.jsonl", SCOPE / "RESULT.json",
             SCOPE / "vehicle/SETUP.json", SCOPE / "vehicle/SENSORS.json.gz"]
    with (OUT / "RESULT.json").open("x") as stream:
        json.dump({"physical_steps": 0, "formal_task": False, "required_m": KERNEL.REQUIRED,
                   "findings": findings, "inputs_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}},
                  stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(findings)


if __name__ == "__main__":
    main()
