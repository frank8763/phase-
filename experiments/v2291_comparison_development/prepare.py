"""Preregister two analytic static paths and check their full-footprint clearance."""
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2291_comparison_development"
sys.path.insert(0, str(ROOT / "experiments/v2282_paired_long_horizon"))
from prepare_route import KNOWN, route_clearance, sha

sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
import exact_footprint as geometry


def main():
    assert os.sched_getaffinity(0) == {4}
    known = json.loads(KNOWN.read_text())
    rear_x, rear_y = -4.3, -2.0
    arc = np.linspace(0, 1.6, 65)
    results = {}
    for task_id, curvature in (("open_straight", 0.0), ("open_turn", 0.4)):
        yaw = curvature * arc
        if curvature:
            path = np.column_stack((rear_x + np.sin(yaw) / curvature,
                                    rear_y + (1 - np.cos(yaw)) / curvature, yaw))
        else:
            path = np.column_stack((rear_x + arc, rear_y + np.zeros_like(arc), yaw))
        bare = route_clearance(path, known, geometry)
        # The registered costmap footprint is the bare rectangle buffered by
        # about 0.151 m, plus 0.05 m cell-center raster uncertainty.
        conservative = bare - 0.151 - math.hypot(0.025, 0.025)
        assert bare >= 0.22 and conservative > 0.0
        end = path[-1]
        goal = end[:2] + 0.3 * np.array([math.cos(end[2]), math.sin(end[2])])
        results[task_id] = {
            "task_id": task_id, "case_id": "WEST_EAST", "dynamic": False,
            "seed": 10060001, "start_xy": [-4.0, -2.0], "start_yaw": 0.0,
            "goal_xy": goal.tolist(), "goal_yaw": float(end[2]),
            "path": path.tolist(), "frame": "rear_axle",
            "path_length_m": 1.6, "continuous_static_clearance_lower_m": bare,
            "buffered_raster_clearance_lower_m": conservative,
            "normal_native_cap": 4000, "stop_native": 2200,
        }
    with (OUT / "TASKS.json").open("x") as stream:
        json.dump({"known_field_sha256": sha(KNOWN), "tasks": results},
                  stream, indent=2, allow_nan=False)
        stream.write("\n")
    for name, record in results.items():
        print(name, record["goal_xy"], record["buffered_raster_clearance_lower_m"])


if __name__ == "__main__":
    main()
