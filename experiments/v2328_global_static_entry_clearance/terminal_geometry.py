"""Measure actual trajectory with the predictor's fixed conservative footprint."""
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2328_global_static_entry_clearance"
KEY = "west_east_full"
sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
import exact_footprint


def main():
    assert os.sched_getaffinity(0) == {4}
    drive = OUT / KEY / "RP-CCR-GUIDED/drive"
    result = json.loads((drive / "RESULT.json").read_text())
    setup = json.loads((drive / "vehicle/SETUP.json").read_text())
    known = setup["known"]
    field = SimpleNamespace(
        half=np.array([.44, .375]), center_local=np.zeros(2),
        rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
        sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
    with np.load(drive / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        q = trace["qpos"]
        yaw = np.arctan2(2*(q[:, 3]*q[:, 6]+q[:, 4]*q[:, 5]), 1-2*(q[:, 5]**2+q[:, 6]**2))
        positions = np.column_stack((q[:, :2], yaw))
        physical = trace["clearance"].copy()
    n = result["normal_native"]
    envelope = np.asarray(exact_footprint.pose_values(field, positions), dtype=float)
    rows = (drive / "COMMON_GUARD.jsonl").read_text().splitlines()
    refused = json.loads(rows[-1])
    assert not refused["accepted"] and refused["origin"]["native_tick"] == n
    previous = json.loads(rows[-2])
    assert previous["accepted"] and previous["origin"]["native_tick"] == n-5
    first_on_east = int(np.flatnonzero(q[:, 0] >= 0)[0]) + 1
    data = {"new_physical_steps": 0, "first_crossing_native": first_on_east,
            "actual_travel_m": float(np.linalg.norm(np.diff(q[:, :2], axis=0), axis=1).sum()),
            "actual_stop_physical_clearance_min_m": float(physical[n:].min()),
            "actual_stop_fixed_rectangle_clearance_min_m": float(envelope[n:].min()),
            "physical_previous_admission_tail_lower_m": previous["checks"][-1]["stop_2200_lower_m"],
            "rejected_options_at_terminal": len(refused["checks"]),
            "best_rejected_terminal_tail_lower_m": max(row["stop_2200_lower_m"] for row in refused["checks"]),
            "unchanged_gate_m": refused["checks"][0]["required_m"]}
    with (OUT / "TERMINAL_MEASURED_GEOMETRY.json").open("x") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
