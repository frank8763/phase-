"""Screen two declared narrow passages in the Phase public static map."""
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2292_narrow_development"
sys.path.insert(0, str(ROOT / "experiments/v2282_paired_long_horizon"))
from prepare_route import KNOWN, route_clearance, sha

sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
import exact_footprint as geometry


def main():
    assert os.sched_getaffinity(0) == {4}
    known = json.loads(KNOWN.read_text())
    layouts = (
        ("north_of_vertical_partition", [-1.1, -0.85], [1.30, -0.85], 0.0),
        ("east_of_horizontal_partition", [-0.67, -0.95], [-0.67, 1.15], math.pi/2),
        ("east_of_horizontal_partition_short", [-0.67, -0.95], [-0.67, 0.95], math.pi/2),
    )
    results = []
    for name, start, goal, yaw in layouts:
        distance = math.dist(start, goal)
        offset = 0.3 * np.asarray([math.cos(yaw), math.sin(yaw)])
        path = np.column_stack((np.linspace(start, goal, math.ceil(distance / 0.025) + 1) - offset,
                                np.full(math.ceil(distance / 0.025) + 1, yaw)))
        bare = route_clearance(path, known, geometry)
        buffered = bare - 0.151 - math.hypot(0.025, 0.025)
        results.append({
            "task_id": name, "start_xy": start, "goal_xy": goal, "start_yaw": yaw, "goal_yaw": yaw,
            "path": path.tolist(), "frame": "rear_axle", "path_length_m": distance,
            "continuous_static_clearance_lower_m": bare,
            "buffered_raster_clearance_lower_m": buffered,
            "geometric_screen_pass": bare >= 0.22 and buffered > 0,
            "physical_reference_executed": False,
        })
    with (OUT / "GEOMETRY_SCREEN_V2.json").open("x") as stream:
        json.dump({"known_map_sha256": sha(KNOWN), "tasks": results, "new_physics_steps": 0},
                  stream, indent=2)
        stream.write("\n")
    eligible = {}
    for row in results:
        if not row["geometric_screen_pass"]:
            continue
        eligible[row["task_id"]] = dict(row, case_id="WEST_EAST", seed=10060001, dynamic=False,
                                       normal_native_cap=5000, stop_native=2200)
    with (OUT / "TASKS.json").open("x") as stream:
        json.dump({"known_field_sha256": sha(KNOWN), "tasks": eligible},
                  stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
