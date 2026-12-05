"""Register the original eight-meter West–East start and target."""
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2323_global_static_pair"
sys.path.insert(0, str(ROOT / "experiments/v2282_paired_long_horizon"))
from prepare_route import KNOWN, route_clearance, sha
sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
import exact_footprint


def main():
    assert os.sched_getaffinity(0) == {4}
    case = next(row for row in json.loads((KNOWN.parent / "SCENE_CASES.json").read_text())
                if row["id"] == "WEST_EAST")
    known = json.loads(KNOWN.read_text())
    candidates = []
    for lift in (1.18, 1.23, 1.28):
        t = np.linspace(0, 1, 801)
        x = -4.3 + 8*t
        y = -2 + lift * np.sin(np.pi*t)**2 + .18*t*t*(3 - 2*t)
        dy_dx = (lift*np.pi*np.sin(2*np.pi*t) + 1.08*t*(1-t))/8
        yaw = np.arctan(dy_dx)
        raw = np.column_stack((x, y, yaw))
        arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(raw[:, :2], axis=0), axis=1))]
        station = np.linspace(0., arc[-1], math.ceil(arc[-1] / .04) + 1)
        path = np.column_stack([np.interp(station, arc, values) for values in raw.T])
        # Refine the piecewise-interpolated registered path, including its root.
        dense_s = np.sort(np.r_[station, np.linspace(0., arc[-1], math.ceil(arc[-1] / .002) + 1)])
        dense_path = np.column_stack([np.interp(dense_s, station, values) for values in path.T])
        lower = route_clearance(dense_path, known, exact_footprint)
        curvature = float(max(abs(np.diff(path[:, 2])/np.diff(station))))
        item = {
            "task_id": "west_east_full", "case_id": case["id"], "seed": 10060001,
            "dynamic": False, "start_xy": case["start_xy"], "goal_xy": case["goal_xy"],
            "start_yaw": case["yaw"], "goal_yaw": 0.0, "path": path.tolist(),
            "frame": "rear_axle", "path_length_m": float(arc[-1]),
            "start_goal_distance_m": math.dist(case["start_xy"], case["goal_xy"]),
            "continuous_static_clearance_lower_m": lower, "max_reference_curvature_m_inv": curvature,
            "normal_native_cap": 24000, "stop_native": 2200, "selected": False,
            "lift_m": lift, "geometric_screen_pass": lower >= .24353421020226934 and curvature <= .50,
        }
        candidates.append(item)
        print(lift, lower, curvature, arc[-1], flush=True)
    chosen = next((row for row in candidates if row["geometric_screen_pass"]), None)
    if chosen:
        chosen["selected"] = True
    for name, value in (
        ("GEOMETRY.json", {"physical_steps": 0, "selection": "first passing", "candidates": candidates}),
        ("TASKS.json", {"known_field_sha256": sha(KNOWN), "tasks": {"west_east_full": chosen} if chosen else {}}),
    ):
        with (OUT / name).open("x") as stream:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write("\n")
    assert chosen, "No registered route satisfies the global geometric screen"


if __name__ == "__main__":
    main()
