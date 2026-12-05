"""Screen both sides of the actor's complete swept segment."""
from collections import deque
import json
import math
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "runs/v2299_visible_crossing_reference"
OUT = ROOT / "runs/v2341_crossing_bypass_geometry"
SIZE = .04
RADIUS = math.hypot(.44, .375)
FLOOR = .24353421020226934 + .002 + SIZE/2
CROSSING_X = -2.44
X_AXIS = np.round(np.arange(-5, 5 + SIZE/2, SIZE), 10)
Y_AXIS = np.round(np.arange(-5 + SIZE/2, 5, SIZE), 10)


def read(path):
    return json.loads(path.read_text())


def point_map(known, center, actor):
    free = np.min(5-abs(center), axis=2)
    for x, y, hx, hy in known["known_rectangles"]:
        distance = abs(center - (x, y)) - (hx, hy)
        outside = np.linalg.norm(np.maximum(distance, 0), axis=2)
        inside = np.minimum(distance.max(axis=2), 0)
        free = np.minimum(free, outside + inside)
    for x, y, r in known["known_circles"]:
        free = np.minimum(free, np.linalg.norm(center-(x, y), axis=2)-r)
    x, y = actor["anchor_xy"]
    delta_y = np.maximum(abs(center[:, :, 1]-y)-actor["amplitude_m"], 0)
    swept = np.hypot(center[:, :, 0]-x, delta_y)-actor["radius_m"]
    return np.minimum(free, swept)-RADIUS


def grid_index(xy):
    index = tuple(round((value-axis[0])/SIZE) for value, axis in zip(xy, (X_AXIS, Y_AXIS)))
    assert np.allclose([X_AXIS[index[0]], Y_AXIS[index[1]]], xy, rtol=0., atol=1e-9)
    return index


def path_for_side(clearance, start, goal, actor, side):
    allowed = clearance >= FLOOR
    line = grid_index((CROSSING_X, start[1]*SIZE + Y_AXIS[0]))[0]
    y_anchor = actor["anchor_xy"][1]
    allowed[line] &= side * (Y_AXIS-y_anchor) > actor["amplitude_m"]
    que = deque([start]) if allowed[start] else deque()
    prior = {start: None} if que else {}
    while que:
        node = que.popleft()
        if node == goal:
            break
        x, y = node
        for candidate in ((x+1,y), (x-1,y), (x,y+1), (x,y-1)):
            cx, cy = candidate
            if 0 <= cx < len(X_AXIS) and 0 <= cy < len(Y_AXIS) and allowed[candidate] and candidate not in prior:
                prior[candidate] = node
                que.append(candidate)
    if goal not in prior:
        return {"reached_goal": False, "reachable_grid_nodes": len(prior),
                "reachable_separator_nodes": sum(index[0] == line for index in prior)}
    node = goal
    path = []
    while node is not None:
        path.append(node)
        node = prior[node]
    path.reverse()
    result = {"reached_goal": True, "reachable_grid_nodes": len(prior), "length_m": (len(path)-1)*SIZE,
              "lower_clearance_after_interpolation_and_reserve_m": float(min(clearance[node] for node in path)-SIZE/2-.002),
              "path_xy": [[float(X_AXIS[x]), float(Y_AXIS[y])] for x, y in path]}
    return result


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {4}
    task = read(RUN / "TASKS.json")["tasks"]["visible_crossing_B"]
    known = read(RUN / "visible_crossing_B/REFERENCE/drive/vehicle/SETUP.json")["known"]
    center = np.stack(np.meshgrid(X_AXIS, Y_AXIS, indexing="ij"), axis=2)
    actor = task["actor"]
    assert actor["axis_xy"] == [0., 1.]
    clearance = point_map(known, center, actor)
    start, goal = grid_index(task["start_xy"]), grid_index(task["goal_xy"])
    results = {"upper": path_for_side(clearance, start, goal, actor, 1),
               "lower": path_for_side(clearance, start, goal, actor, -1)}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"new_physical_steps": 0, "kinematic_admission": False, "grid_resolution_m": SIZE,
                   "screened_center_clearance_floor_m": FLOOR, "sides": results}, stream, indent=2, allow_nan=False)
        stream.write("\n")
