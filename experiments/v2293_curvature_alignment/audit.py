"""Recompute a recorded DWA refusal and quantify RP-CCR's domain mismatch."""
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
TURN = ROOT / "runs/v2291_comparison_development/open_turn"
OUT = ROOT / "runs/v2293_curvature_alignment"
BOUND = 1 / 1.32


def read(path):
    return json.loads(path.read_text())


def last_decision(method):
    with (TURN / method / "drive/DECISIONS.jsonl").open() as stream:
        row = json.loads(list(stream)[-1])
    assert row["kind"] == "TERMINAL_REFUSAL"
    v, w = row["native_command"]
    assert v > 0 and abs(w) / v > BOUND
    return row


def audit_dwa(row):
    path = ROOT / "experiments/v1676_dwa_bounded_proposal/reference.py"
    spec = importlib.util.spec_from_file_location("v2293_dwa", path)
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    source = {str(reference.UP.relative_to(ROOT)): hashlib.sha256(reference.UP.read_bytes()).hexdigest()}
    config = read(ROOT / "runs/v1806_dwa_common_phase/REFERENCE_CONFIG.json")
    with gzip.open(TURN / "DWA/drive/vehicle/SENSORS.json.gz", "rt") as stream:
        scan = json.load(stream)[-1]
    assert scan["native_tick"] == row["native_tick"]
    ranges = np.asarray(scan["ranges"])
    angles = scan["yaw"] + np.arange(len(ranges)) * math.tau / len(ranges)
    points = np.asarray(scan["xy"]) + ranges[:,None] * np.column_stack((np.cos(angles),np.sin(angles)))
    points = points[ranges < 3.0 - 1e-8]
    goal = read(ROOT/"runs/v2291_comparison_development/TASKS.json")["tasks"]["open_turn"]["goal_xy"]

    def run(parameters):
        query, counters, _, _, _ = reference.bind(np, source, parameters)
        selected, _ = query(row["body"], goal, points)
        return [float(value) for value in selected], counters

    old, old_counts = run(config)
    assert old == row["native_command"]
    aligned, aligned_counts = run(dict(config, maximum_curvature=BOUND))
    assert aligned[0] >= 0 and abs(aligned[1]) <= aligned[0] * BOUND + 1e-12
    return {"tick": row["native_tick"], "original": old, "same_frame_with_shared_bound": aligned,
            "old_counts": old_counts, "aligned_counts": aligned_counts}


def audit_rpccr(row):
    v, w = row["native_command"]
    discrete_target = math.atan(0.6 * w / v)
    common_target = math.atan(0.6 * BOUND)
    return {"tick": row["native_tick"], "original": [v,w],
            "original_curvature": abs(w) / v, "inferred_target_steering_rad": discrete_target,
            "shared_target_steering_limit_rad": common_target,
            "analytical_profile_regenerated": False}


def main():
    assert os.sched_getaffinity(0) == {4}
    result = {"new_physical_steps": 0, "common_curvature_bound": BOUND,
              "DWA": audit_dwa(last_decision("DWA")),
              "RP-CCR": audit_rpccr(last_decision("RP-CCR"))}
    with (OUT / "AUDIT.json").open("x") as stream:
        json.dump(result,stream,indent=2,allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
