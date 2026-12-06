"""Search signed routes with a heading-aware goal and continuous edge clearance."""
import hashlib
import heapq
import json
import math
import os
from types import SimpleNamespace

import numpy as np

from dispatch import OUT, PLANNER, ROOT, SCOPES, load


FLOOR = .26
MAX_EXPANSIONS = 16000
RADIUS = math.hypot(.74, .375)
ARCS = tuple((gear, curvature) for gear in (1, -1) for curvature in np.linspace(-.5, .5, 7))
OFFSETS = np.arange(1, 7) * .04


def read(path):
    return json.loads(path.read_bytes())


def geometric_search(row, planner):
    task, known = row["task"], row["public_map"]
    field = SimpleNamespace(
        half=np.array([.44, .375]), center_local=np.array([.30, 0.]),
        rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
        sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
    target = task["goal_xy"]
    target_yaw = task["goal_yaw"]
    start_yaw = task["start_yaw"]
    start = np.r_[np.asarray(task["start_xy"]) - .30 * np.array([math.cos(start_yaw), math.sin(start_yaw)]), start_yaw]
    initial = float(planner.exact_footprint.pose_values(field, start)[0])
    assert initial >= FLOOR

    def errors(pose):
        return math.dist(planner.body(pose), target), abs(math.remainder(pose[2] - target_yaw, math.tau))

    def rank(pose):
        distance, heading = errors(pose)
        return distance + .35 * heading

    states, parents, pieces, gears = [start], [-1], [None], [1]
    costs = {(*planner.key(start), 1): 0.}
    queue = [(1.45 * rank(start), 0., 0)]
    expanded, near_edges, closest = 0, 0, errors(start)[0]
    while queue and expanded < MAX_EXPANSIONS:
        _, cost, index = heapq.heappop(queue)
        pose, direction = states[index], gears[index]
        if cost > costs[(*planner.key(pose), direction)]:
            continue
        expanded += 1
        distance, heading = errors(pose)
        closest = min(closest, distance)
        if distance <= .32 and heading <= .10:
            chain = []
            while parents[index] >= 0:
                segment = pieces[index]
                chain.append(np.column_stack((segment, np.full(len(segment), gears[index]))))
                index = parents[index]
            path = np.vstack((np.r_[start, 1.], *reversed(chain)))
            clearance = planner.route_clearance(path[:, :3], known, planner.exact_footprint)
            return {
                "status": "PLANNED_SIGNED_FULL_POSE" if clearance >= FLOOR else "FULL_PATH_CONTINUOUS_REFUSAL",
                "expanded": expanded, "near_threshold_edge_checks": near_edges, "terminal_distance_m": distance,
                "terminal_heading_rad": heading, "clearance_m": clearance,
                "gear_switches": int(np.count_nonzero(np.diff(path[1:, 3]))),
                "reverse_samples": int(np.count_nonzero(path[1:, 3] < 0.)), "path": path.tolist()}

        candidates = []
        for gear, curvature in ARCS:
            arc = gear * OFFSETS
            yaw = pose[2] + curvature * arc
            if curvature:
                x = pose[0] + (np.sin(yaw) - math.sin(pose[2])) / curvature
                y = pose[1] - (np.cos(yaw) - math.cos(pose[2])) / curvature
            else:
                x = pose[0] + arc * math.cos(pose[2])
                y = pose[1] + arc * math.sin(pose[2])
            candidates.append(np.column_stack((x, y, yaw)))
        clearance = planner.exact_footprint.pose_values(field, np.concatenate(candidates))
        clearance = clearance.reshape(len(ARCS), len(OFFSETS))
        start_clearance = float(planner.exact_footprint.pose_values(field, pose)[0])
        for edge, values, (gear, curvature) in zip(candidates, clearance, ARCS, strict=True):
            sampled = min(start_clearance, float(values.min()))
            if sampled < FLOOR:
                continue
            new = cost + .24 * (1. if gear > 0 else 1.8) + (.65 if gear != direction else 0.)
            new += .045 * abs(curvature / .5) + .18 * max(0., .30 - sampled)
            endpoint = edge[-1]
            key = (*planner.key(endpoint), gear)
            if new >= costs.get(key, math.inf):
                continue
            interpolation_error = .02 * (1 + RADIUS * abs(curvature))
            if sampled - interpolation_error < FLOOR:
                near_edges += 1
                if planner.route_clearance(np.vstack((pose, edge)), known, planner.exact_footprint) < FLOOR:
                    continue
            costs[key] = new
            child = len(states)
            states.append(endpoint)
            parents.append(index)
            pieces.append(edge)
            gears.append(gear)
            heapq.heappush(queue, (new + 1.45 * rank(endpoint), new, child))
    return {"status": "NO_SIGNED_FULL_POSE_IN_BOUND", "expanded": expanded, "near_threshold_edge_checks": near_edges,
            "closest_body_distance_m": closest, "initial_clearance_m": initial}


def main():
    assert os.sched_getaffinity(0) == {4} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    for name, sha in read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
    planner = load(PLANNER, "phase_v2631_exact_forward_geometry")
    assert planner.FLOOR == FLOOR
    results = {}
    for label, scope in SCOPES.items():
        row, = [case for case in read(scope / "drive/RESULT.json")["cases"] if case["task"]["task_id"] == label]
        results[label] = geometric_search(row, planner)
    output = OUT / "drive/RESULT.json"
    output.parent.mkdir()
    output.write_text(json.dumps({"completed": True, "cases": results, "formal_assignments_preserved": 8,
                                  "new_physical_steps": 0, "new_formal_assignments": 0, "physical_authority": False},
                                 indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
