"""Register the two complete static routes before observing candidate outcomes."""
import json
import math
import os
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2330_static_terminal_alignment"
sys.path.insert(0, str(ROOT / "experiments/v2282_paired_long_horizon"))
from prepare_route import KNOWN, route_clearance, sha
sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
import exact_footprint


def task(name, path, start, goal, yaw):
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(path[:, :2], axis=0), axis=1))]
    dense_s = np.sort(np.r_[arc, np.linspace(0, arc[-1], math.ceil(arc[-1]/.002)+1)])
    dense = np.column_stack([np.interp(dense_s, arc, x) for x in path.T])
    clearance = route_clearance(dense, json.loads(KNOWN.read_text()), exact_footprint)
    curvature = float(np.max(np.abs(np.diff(path[:, 2])/np.diff(arc))))
    assert clearance >= .26 and curvature <= .706, (name, clearance, curvature)
    return {"task_id": name, "case_id": "WEST_EAST", "seed": 10060001, "dynamic": False,
            "start_xy": start, "goal_xy": goal, "start_yaw": yaw, "goal_yaw": yaw,
            "path": path.tolist(), "frame": "rear_axle", "path_length_m": float(arc[-1]),
            "continuous_static_clearance_lower_m": clearance, "normal_native_cap": 24000,
            "stop_native": 2200, "pose_stop_radius_m": .34, "max_route_curvature_m_inv": curvature,
            "start_goal_distance_m": math.dist(start, goal)}


def main():
    assert os.sched_getaffinity(0) == {4}
    prior = ROOT / "runs/v2328_global_static_entry_clearance/TASKS.json"
    path = np.asarray(json.loads(prior.read_text())["tasks"]["west_east_full"]["path"])
    i = np.searchsorted(path[:, 0], 1.05)
    x0, y0, yaw0 = path[i]
    x1, y1 = 3.12, -1.69
    x = path[i:, 0]
    t = np.clip((x-x0)/(x1-x0), 0., 1.)
    m0 = math.tan(yaw0)*(x1-x0)
    y = (2*t**3-3*t*t+1)*y0 + (t**3-2*t*t+t)*m0 + (-2*t**3+3*t*t)*y1
    dydx = ((6*t*t-6*t)*y0+(3*t*t-4*t+1)*m0+(-6*t*t+6*t)*y1)/(x1-x0)
    path[i:, 1] = y
    path[i:, 2] = np.arctan(dydx)
    reverse = path[::-1].copy()
    offset = .6*np.column_stack((np.cos(reverse[:, 2]), np.sin(reverse[:, 2])))
    reverse[:, :2] += offset
    reverse[:, 2] += math.pi
    records = {
        "west_east_aligned": task("west_east_aligned", path, [-4.,-1.96], [4.,-2.], 0.),
        "east_west_aligned": task("east_west_aligned", reverse, [4.,-1.69], [-4.,-2.], math.pi),
    }
    with (OUT/"TASKS.json").open("x") as stream:
        json.dump({"known_field_sha256": sha(KNOWN), "tasks": records},stream,indent=2)
        stream.write("\n")
    for key, row in records.items():
        print(key, row["path_length_m"], row["continuous_static_clearance_lower_m"], row["max_route_curvature_m_inv"])


if __name__ == "__main__":
    main()
