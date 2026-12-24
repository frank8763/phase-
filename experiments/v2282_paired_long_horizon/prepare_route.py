"""Freeze one known-map route for the common_02 development repair."""
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2282_paired_long_horizon/route_repair_common_02"
REGISTRY = ROOT / "runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json"
KNOWN = ROOT / "experiments/v855_renewal_worker/KNOWN_FIELD.json"
GRID = ROOT / "experiments/v1331_common_static_map/PUBLIC_STATIC_GRID.json"
PARAMS = ROOT / "experiments/v1370_overnight_controller_matrix/rpp_default_params.json"
TASK_ID = "common_02"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def task_definition():
    return next(row["task"] for row in json.loads(REGISTRY.read_text())["tasks"]
                if row["task"]["task_id"] == TASK_ID)


def check_clearance(poses, field, geometry):
    """Bound clearance between samples using translation and footprint rotation."""
    radius = math.hypot(0.74, 0.375)
    middle, errors = [], []
    for start, stop in zip(poses[:-1], poses[1:]):
        translation = math.dist(start[:2], stop[:2])
        rotation = math.remainder(stop[2] - start[2], math.tau)
        count = max(1, math.ceil((translation + radius * abs(rotation)) / 0.008))
        fraction = (np.arange(count) + 0.5) / count
        middle.extend(np.column_stack((
            start[:2] + fraction[:, None] * (stop[:2] - start[:2]),
            start[2] + fraction * rotation,
        )))
        errors.extend([(translation + radius * abs(rotation)) / (2 * count)] * count)
    return float(np.min(geometry.pose_values(field, middle) - errors))


def route_clearance(poses, known, geometry):
    field = SimpleNamespace(
        half=np.array([0.44, 0.375]), center_local=np.array([0.3, 0.0]),
        rectangles=np.asarray(known["known_rectangles"]),
        circles=np.asarray(known["known_circles"]),
        sensor_points=[], sensor_extra=0.0,
        config=SimpleNamespace(lower=-5.0, upper=5.0),
    )
    return check_clearance(poses, field, geometry)


def main():
    assert os.sched_getaffinity(0) == {4}
    sys.path.insert(0, str(ROOT / "experiments/v1370_overnight_controller_matrix"))
    from observed_route import geometry, propose, revalidate
    from segments import split

    task = task_definition()
    known = json.loads(KNOWN.read_text())
    start = [*task["start_xy"], task["start_yaw"], 0.0, 0.0]
    goal = task["goal_xy"]
    route, search = propose(known, start, goal, None, guard=0.22)
    assert route is not None and search["status"] == "GLOBAL_GOAL_PATH"
    # The bounded pilot uses an uninterrupted forward segment.
    segments = split(route)
    assert len(segments) == 1 and segments[0]["gear"] == 1
    checked, _ = revalidate(known, route, start, None, guard=0.22)
    assert checked
    poses = route[:, :3]
    minimum = route_clearance(poses, known, geometry)
    assert minimum >= 0.22
    # Reject the legacy straight line independently of planner search.
    straight = np.asarray([[start[0] - 0.3, start[1], 0.0],
                           [goal[0] - 0.3, goal[1], 0.0]])
    straight_minimum = route_clearance(straight, known, geometry)
    assert straight_minimum < 0.15
    end = poses[-1]
    end_body = end[:2] + 0.3 * np.array([math.cos(end[2]), math.sin(end[2])])
    assert math.dist(end_body, goal) <= 0.37
    source_inputs = [REGISTRY, KNOWN, GRID, PARAMS]
    record = {
        "task_id": TASK_ID,
        "frame": "rear_axle",
        "source_sha256": {str(p.relative_to(ROOT)): sha(p) for p in source_inputs},
        "path": poses.tolist(),
        "length_m": float(np.linalg.norm(np.diff(poses[:, :2], axis=0), axis=1).sum()),
        "continuous_static_clearance_lower_m": minimum,
        "old_straight_static_clearance_lower_m": straight_minimum,
        "end_body_goal_distance_m": math.dist(end_body, goal),
        "end_heading_error_rad": abs(math.remainder(end[2] - task["goal_yaw"], math.tau)),
        "actor_truth_used": False,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "PUBLIC_ROUTE.json").open("x") as stream:
        json.dump(record, stream, indent=2, allow_nan=False)
    print(json.dumps({key: value for key, value in record.items() if key != "path"}))


if __name__ == "__main__":
    main()
