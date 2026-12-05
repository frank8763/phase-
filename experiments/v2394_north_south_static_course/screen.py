"""Find fixed forward rear-axle courses with explicit terminal pose gates."""
from datetime import datetime, timezone
import heapq
import json
import math
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2394_north_south_static_course"
STATIC = ROOT / "experiments/v855_renewal_worker"
sys.path[:0] = [str(STATIC), str(ROOT / "experiments/v2282_paired_long_horizon")]
import exact_footprint
from prepare_route import route_clearance

STEP = np.arange(1, 7)*.04
CURVES = np.linspace(-.5, .5, 7)
FLOOR = .26
MAX_EXPANSIONS = 16000


def key(pose):
    return round(pose[0]/.1), round(pose[1]/.1), round((pose[2] % math.tau)/math.tau*72)%72


def body(pose):
    return pose[:2]+.3*np.array([math.cos(pose[2]), math.sin(pose[2])])


def search(task, field, known):
    start = np.r_[np.asarray(task["start_xy"])-.3*np.array([math.cos(task["start_yaw"]), math.sin(task["start_yaw"])]), task["start_yaw"]]
    goal, yaw_goal = task["goal_xy"], task["goal_yaw"]
    initial = float(exact_footprint.pose_values(field, [start])[0])
    if initial < FLOOR:
        return {"status": "INITIAL_GEOMETRY_BELOW_FLOOR", "initial_clearance_m": initial, "task": task}

    def error(pose):
        return math.dist(body(pose), goal), abs(math.remainder(pose[2]-yaw_goal, math.tau))

    states, parent, segments = [start], [-1], [None]
    best = {key(start): 0.}
    queue = [(sum(error(start)), 0., 0)]
    expanded, chosen, closest = 0, None, math.dist(task["start_xy"], goal)
    stop = time.monotonic()+60
    while queue and expanded < MAX_EXPANSIONS and time.monotonic() < stop:
        _, score, slot = heapq.heappop(queue)
        pose = states[slot]
        if score > best.get(key(pose), math.inf):
            continue
        distance, heading = error(pose)
        closest = min(closest, distance)
        expanded += 1
        if distance <= .32 and heading <= .10:
            chosen = slot
            break
        edges = []
        for turning in CURVES:
            angles = pose[2]+turning*STEP
            if turning == 0:
                x = pose[0]+STEP*math.cos(pose[2])
                y = pose[1]+STEP*math.sin(pose[2])
            else:
                x = pose[0]+(np.sin(angles)-math.sin(pose[2]))/turning
                y = pose[1]-(np.cos(angles)-math.cos(pose[2]))/turning
            edges.append(np.column_stack((x, y, angles)))
        margins = exact_footprint.pose_values(field, np.concatenate(edges)).reshape(len(edges), len(STEP))
        for turning, edge, values in zip(CURVES, edges, margins, strict=True):
            if float(values.min()) < FLOOR+.025:
                continue
            pose_end = edge[-1]
            packed = key(pose_end)
            total = score+.24+.045*abs(turning)
            if total >= best.get(packed, math.inf):
                continue
            best[packed] = total
            i = len(states)
            states.append(pose_end)
            parent.append(slot)
            segments.append(edge)
            end_distance, end_heading = error(pose_end)
            heapq.heappush(queue, (total+1.45*(end_distance+.35*end_heading), total, i))
    note = {"expanded": expanded, "initial_clearance_m": initial, "closest_body_distance_m": closest,
            "stopped_by_wall_limit": time.monotonic() >= stop}
    if chosen is None:
        return {**note, "status": "NO_QUALIFIED_ROUTE_IN_BOUND", "task": task}
    child = chosen
    chain = []
    while parent[child] >= 0:
        chain.append(segments[child])
        child = parent[child]
    path = np.vstack((start, *reversed(chain)))
    certified = route_clearance(path, known, exact_footprint)
    final_distance, final_heading = error(states[chosen])
    if certified < FLOOR:
        return {**note, "status": "CONTINUOUS_CLEARANCE_REJECTED", "continuous_clearance_m": certified, "task": task}
    return {**note, "status": "PLANNED_FULL_POSE", "continuous_clearance_m": certified,
            "planned_end_goal_distance_m": final_distance, "planned_end_heading_error_rad": final_heading,
            "task": {**task, "path": path.tolist(), "frame": "rear_axle", "continuous_static_clearance_lower_m": certified,
                     "path_length_m": float(np.linalg.norm(np.diff(path[:, :2], axis=0), axis=1).sum())}}


def main():
    assert os.sched_getaffinity(0) == {4}
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    pid = os.getpid()
    tick = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    (OUT / "OWNED_CHILD").write_text(f"phase-v2394-vertical-route-screen {pid} {tick} {boot}\n")
    canonical = next(row for row in json.loads((STATIC / "SCENE_CASES.json").read_text()) if row["id"] == "NORTH_SOUTH")
    known = json.loads((STATIC / "KNOWN_FIELD.json").read_text())
    field = SimpleNamespace(half=np.array([.44, .375]), center_local=np.array([.30, 0.]),
        rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]), sensor_points=[],
        sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
    cases = []
    for reverse, name in ((False, "north_south_full_pose"), (True, "south_north_full_pose")):
        start, goal = canonical["start_xy"], canonical["goal_xy"]
        yaw = canonical["yaw"]
        if reverse:
            start, goal = goal, start
            yaw = -yaw
        task = {"task_id": name, "case_id": "NORTH_SOUTH", "start_xy": start, "goal_xy": goal, "start_yaw": yaw,
                "goal_yaw": yaw, "seed": 10060103, "dynamic": False, "normal_native_cap": 24000,
                "stop_native": 2200, "pose_stop_radius_m": .34, "start_goal_distance_m": math.dist(start, goal)}
        cases.append(search(task, field, known))
    (OUT / "drive/RESULT.json").write_text(json.dumps({"cases": cases, "new_physical_steps": 0,
                         "new_formal_tasks": 0}, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
