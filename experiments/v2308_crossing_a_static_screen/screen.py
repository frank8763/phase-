"""Bound static clearance on seven smooth same-endpoint A paths."""
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
WORKER = ROOT / "experiments/v855_renewal_worker"
OUT = ROOT / "runs/v2308_crossing_a_static_screen"
sys.path.insert(0, str(WORKER))
from exact_footprint import pose_values

OFFSETS = (0., -.05, .05, -.10, .10, -.15, .15)
REQUIRED = .24353421020226934


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    assert os.sched_getaffinity(0) == {4}
    known_path = WORKER / "KNOWN_FIELD.json"
    tasks_path = ROOT / "runs/v2299_visible_crossing_reference/TASKS.json"
    known = json.loads(known_path.read_text())
    task = json.loads(tasks_path.read_text())["tasks"]["visible_crossing_A"]
    x0, y0 = task["start_xy"]
    x1, y1 = task["goal_xy"]
    assert y0 == y1 and task["start_yaw"] == task["goal_yaw"] == 0 and x1 > x0
    length = x1-x0
    grid = np.linspace(0., length, math.ceil(length/.001)+1)
    footprint = SimpleNamespace(
        half=np.array([.44, .375]), center_local=np.zeros(2),
        rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
        sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
    results = []
    for amplitude in OFFSETS:
        u = np.pi * grid / length
        x = x0 + grid
        y = y0 + amplitude * np.sin(u)**2
        tangent = amplitude * math.pi/length * np.sin(2*u)
        poses = np.c_[x, y, np.arctan(tangent)]
        sampled = pose_values(footprint, poses)
        # Speed of rectangular points per metre of longitudinal coordinate.
        # Clearance to a fixed closed obstacle is 1-Lipschitz in that motion.
        curvature_upper = abs(amplitude)*2*(math.pi/length)**2
        support_movement = math.hypot(1., abs(amplitude)*math.pi/length) + math.hypot(.44, .375)*curvature_upper
        between_samples = .5 * (grid[1]-grid[0]) * support_movement
        lower = float(sampled.min()) - between_samples
        i = int(sampled.argmin())
        results.append({"lateral_offset_m": amplitude, "static_sample_min_m": float(sampled[i]),
                        "worst_body_xyyaw": poses[i].tolist(),
                        "continuous_static_lower_m": lower, "interpolation_reserve_m": between_samples,
                        "curvature_upper_inverse_m": curvature_upper,
                        "static_gate_admitted": bool(lower >= REQUIRED and curvature_upper <= 1/1.32)})
    report = {"physical_steps": 0, "formal_task": False, "required_static_m": REQUIRED,
              "start": task["start_xy"], "goal": task["goal_xy"], "results": results,
              "input_sha256": {str(path.relative_to(ROOT)): sha(path) for path in (known_path, tasks_path)}}
    with (OUT / "RESULT.json").open("x") as file:
        json.dump(report, file, indent=2, allow_nan=False)
        file.write("\n")
    print(results)


if __name__ == "__main__":
    main()
