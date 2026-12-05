"""Measure completed static trajectories with the shared conservative footprint."""
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2330_static_terminal_alignment"
sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
from exact_footprint import pose_values

PREDICTED_FLOOR = .24353421020226934


def read(path):
    return json.loads(path.read_text())


def readout(path, terminal):
    setup = read(path / "vehicle/SETUP.json")
    known = setup["known"]
    footprint = SimpleNamespace(
        half=np.array([.44, .375]), center_local=np.zeros(2),
        rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
        sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
    with np.load(path / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as archive:
        q = archive["qpos"]
        yaw = np.arctan2(2*(q[:, 3]*q[:, 6]+q[:, 4]*q[:, 5]), 1-2*(q[:, 5]**2+q[:, 6]**2))
        poses = np.column_stack((q[:, :2], yaw))
        actual = archive["clearance"].copy()
        assert terminal["actual_native"] == len(poses) and len(poses) == terminal["normal_native"] + 2200
    distance = np.asarray(pose_values(footprint, poses), dtype=float)
    breaches = np.flatnonzero(distance < PREDICTED_FLOOR)
    cross = np.flatnonzero(poses[:, 0] >= 0 if terminal["task"] == "west_east_aligned" else poses[:, 0] <= 0)
    record = {
        "task": terminal["task"], "method": terminal["method"], "arrived": terminal["development_pose_arrival"],
        "actual_native": len(poses), "measured_travel_m": float(np.linalg.norm(np.diff(poses[:, :2], axis=0), axis=1).sum()),
        "first_crossing_x0_native": int(cross[0]+1) if len(cross) else None,
        "minimum_actual_clearance_m": float(actual.min()),
        "minimum_fixed_footprint_along_measured_trajectory_m": float(distance.min()),
        "first_below_predictive_floor_along_measured_trajectory_native": int(breaches[0]+1) if len(breaches) else None,
        "observed_poses_below_predictive_floor": len(breaches),
    }
    if terminal["termination"] == "COMMON_STATIC_PREDICTION_AND_BRAKE_REFUSED":
        with (path / "COMMON_GUARD.jsonl").open() as stream:
            last = None
            for line in stream:
                last = json.loads(line)
        assert not last["accepted"] and last["origin"]["native_tick"] == terminal["normal_native"]
        candidates = [attempt for attempt in last["checks"] if "stop_2200_lower_m" in attempt]
        record["refused_candidates"] = len(last["checks"])
        record["best_refused_predicted_stop_clearance_m"] = max(
            (attempt["stop_2200_lower_m"] for attempt in candidates), default=None)
    return record


def main():
    assert os.sched_getaffinity(0) == {4}
    rows = [readout(path.parent, read(path)) for path in sorted(OUT.glob("*/*/drive/RESULT.json"))]
    data = {
        "new_physical_steps": 0, "geometry_only": True,
        "observed_path_analysis_does_not_establish_predictive_admission": True,
        "predicted_clearance_gate_m": PREDICTED_FLOOR, "rows": rows,
    }
    temporary = OUT / "STATIC_ENVELOPE_READOUT.tmp"
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    temporary.replace(OUT / "STATIC_ENVELOPE_READOUT.json")


if __name__ == "__main__":
    main()
