"""Raise entrance position 4 cm and taper it to zero on the same global route."""
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2328_global_static_entry_clearance"
SOURCE = ROOT / "runs/v2323_global_static_pair/TASKS.json"
sys.path.insert(0, str(ROOT / "experiments/v2282_paired_long_horizon"))
from prepare_route import KNOWN, route_clearance
sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
import exact_footprint


def main():
    assert os.sched_getaffinity(0) == {4}
    content = json.loads(SOURCE.read_text())
    task = content["tasks"]["west_east_full"]
    path = np.asarray(task["path"])
    untouched = path.copy()
    t = np.clip((path[:, 0] + 4.3) / 1.6, 0., 1.)
    dy = .04 * (1 - t*t*(3-2*t))
    derivative = -.04*6*t*(1-t)/1.6
    path[:, 1] += dy
    path[:, 2] = np.arctan(np.tan(path[:, 2]) + derivative)
    assert np.array_equal(path[t == 1], untouched[t == 1]) or np.max(
        np.abs(path[t == 1] - untouched[t == 1])) <= 1e-15
    path[t == 1] = untouched[t == 1]
    task.update(start_xy=[-4., -1.96], path=path.tolist(),
                start_goal_distance_m=math.dist([-4., -1.96], task["goal_xy"]),
                path_length_m=float(np.linalg.norm(np.diff(path[:, :2], axis=0), axis=1).sum()),
                entry_y_offset_m=.04, blend_distance_m=1.6)
    axis = np.r_[0., np.cumsum(np.linalg.norm(np.diff(path[:, :2], axis=0), axis=1))]
    dense_axis = np.sort(np.r_[axis, np.linspace(0., axis[-1], math.ceil(axis[-1]/.002) + 1)])
    dense = np.column_stack([np.interp(dense_axis, axis, q) for q in path.T])
    known = json.loads(KNOWN.read_text())
    lower = route_clearance(dense, known, exact_footprint)
    task["continuous_static_clearance_lower_m"] = lower
    maximum = float(np.max(np.abs(np.diff(path[:, 2])/np.diff(axis))))
    task["max_reference_curvature_m_inv"] = maximum
    assert lower >= .26 and maximum <= .50
    print({"clearance_lower_m":lower, "length_m":task["path_length_m"], "max_curvature":maximum})
    with (OUT / "TASKS.json").open("x") as stream:
        json.dump(content, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
