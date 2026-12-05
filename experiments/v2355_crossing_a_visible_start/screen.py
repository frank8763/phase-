"""Screen a small, fixed A-route redesign against sensor and clearance gates."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2355_crossing_a_visible_start"
PARENT = ROOT / "runs/v2353_fresh_crossing_a_reference"
VEHICLE = PARENT / "visible_crossing_A/REFERENCE/drive/vehicle"
sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
from exact_footprint import pose_values

X_GRID = (-4.0, -4.1, -4.2, -4.3)
Y_SHIFTS = (0., .04, .08)
PREDICTED_GATE = .24353421020226934
BODY = np.array([.44, .375])
SPEED = .08


def sampled_ranges(xy, rect, circ):
    distances = np.arange(0., 3.000001, .08)
    angles = np.arange(32) * 2*np.pi/32
    direction = np.column_stack((np.cos(angles), np.sin(angles))).astype(np.float32)
    points = (np.asarray(xy, np.float32)[None, None, :] +
              direction[:, None, :]*distances.astype(np.float32)[None, :, None]).astype(float)
    hit = np.any((points < -5.) | (points > 5.), axis=-1)
    for x, y, hx, hy in rect:
        hit |= np.all(abs(points-[x, y]) <= [hx, hy], axis=-1)
    for x, y, radius in circ:
        hit |= np.sum((points-[x, y])**2, axis=-1) <= radius*radius
    return np.min(np.where(hit, distances, 3.), axis=1)


def actor_clearance(xy, times, actor, phase):
    actor_xy = np.asarray(actor["anchor_xy"]) + np.asarray(actor["axis_xy"]) * (
        actor["amplitude_m"]*np.sin(actor["omega_rad_s"]*times+phase))[:, None]
    outside = abs(actor_xy-xy)-BODY
    return np.linalg.norm(np.maximum(outside, 0), axis=1) + np.minimum(outside.max(axis=1), 0) - actor["radius_m"]


def candidate(old, field, x, shift):
    y = round(old["start_xy"][1]+shift, 10)
    start, goal = np.array([x, y]), np.array([old["goal_xy"][0], y])
    actor = old["actor"]
    phase = old["phase"]
    stationary_actor = np.asarray(actor["anchor_xy"])+np.asarray(actor["axis_xy"]) * actor["amplitude_m"]*np.sin(phase)
    known = sampled_ranges(start, field.rectangles, field.circles)
    world = sampled_ranges(start, field.rectangles, [*field.circles, [*stationary_actor, actor["radius_m"]]])
    visible = np.flatnonzero((known-world > .1201) & (world > .11) & (world < 2.88))
    xs = np.linspace(x, goal[0], 1501)
    course = np.column_stack((xs, np.full(len(xs), y)))
    static = float(pose_values(field, np.column_stack((course, np.zeros(len(xs))))).min()-(xs[1]-xs[0])/2)
    clock = (xs-x)/SPEED
    worst = []
    for shift_s in (-.5, 0., .5):
        delay = old["oracle_wait_s"]+shift_s
        arrival = delay+clock[-1]
        waiting = actor_clearance(start, np.linspace(0, delay, 751), actor, phase)
        driving = actor_clearance(course, delay+clock, actor, phase)
        stopping = actor_clearance(goal, np.linspace(arrival, arrival+22., 441), actor, phase)
        worst.append(float(min(waiting.min(), driving.min(), stopping.min())-.0021))
    dynamic = min(worst)-actor["amplitude_m"]*actor["omega_rad_s"]*.25
    nominal = min(static, dynamic)
    admitted = bool(len(visible) and static >= PREDICTED_GATE+.002 and nominal >= .18)
    path_x = np.linspace(x-.3, goal[0]-.3, 1+round((goal[0]-x)/.025))
    task = {**old, "start_xy": start.tolist(), "goal_xy": goal.tolist(),
            "path": np.column_stack((path_x, np.full(len(path_x), y), np.zeros(len(path_x)))).tolist(),
            "nominal_clearance_lower_m": nominal}
    return {"start_xy": start.tolist(), "goal_xy": goal.tolist(), "static_route_lower_m": static,
            "fixed_wait_reference_lower_m": nominal, "first_actor_rays": visible.tolist(),
            "known_minus_world_range_m": (known-world)[visible].tolist(), "geometrically_eligible": admitted}, task


def main():
    assert os.sched_getaffinity(0) == {4}
    tasks = PARENT / "TASKS.json"
    setup = VEHICLE / "SETUP.json"
    old = json.loads(tasks.read_text())["tasks"]["visible_crossing_A"]
    known = json.loads(setup.read_text())["known"]
    field = SimpleNamespace(half=BODY, center_local=np.zeros(2), sensor_points=[], sensor_extra=0.,
        rectangles=np.asarray(known["known_rectangles"], np.float32).astype(float),
        circles=np.asarray(known["known_circles"], np.float32).astype(float),
        config=SimpleNamespace(lower=-5., upper=5.))
    actor = old["actor"]
    native_actor = [actor["anchor_xy"][0], actor["anchor_xy"][1]-actor["amplitude_m"], actor["radius_m"]]
    with gzip.open(VEHICLE / "SENSORS.json.gz", "rt") as f:
        actual = np.asarray(json.load(f)[0]["raw_lidar"])*3.
    original = sampled_ranges(old["start_xy"], field.rectangles, [*field.circles, native_actor])
    error = float(np.max(abs(original-actual)))
    assert error <= 2e-7, error
    rows = [candidate(old, field, x, shift) for shift in Y_SHIFTS for x in X_GRID]
    chosen = next((task for info, task in rows if info["geometrically_eligible"]), None)
    with (OUT / "drive/RESULT.json").open("x") as f:
        json.dump({"new_physical_steps": 0, "old_actual_first_ray_sample_error_m": error,
                   "source_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                     for p in (tasks, setup, VEHICLE / "SENSORS.json.gz")},
                   "screened": [info for info, _ in rows], "selected_task": chosen}, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
