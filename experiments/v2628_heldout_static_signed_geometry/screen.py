"""Screen signed whole-route geometry on the original two unexecuted layouts."""
import hashlib
import json
import math
import os
from types import MethodType, SimpleNamespace

import numpy as np

from dispatch import EXP, OUT, PLANNER, ROOT, SCOPES, load


def read(path):
    return json.loads(path.read_bytes())


def cross_section_upper_bound(field):
    y = np.linspace(-5., 5., 501)
    headings = np.linspace(0., math.tau, 360, endpoint=False)
    yy, angles = np.meshgrid(y, headings, indexing="ij")
    poses = np.column_stack((np.zeros(yy.size), yy.ravel(), angles.ravel()))
    maximum = 0.
    for start in range(0, len(poses), 2048):
        maximum = max(maximum, float(field.pose_values(poses[start:start + 2048]).max()))
    remainder = .01 + math.hypot(.74, .375) * math.pi / len(headings)
    return {"cut_x_m": 0., "max_sample_separation_m": maximum, "lipschitz_remainder_m": remainder,
            "max_possible_separation_upper_m": maximum + remainder}


def screen(row, planner, signed):
    task, known = row["task"], row["public_map"]
    field = SimpleNamespace(
        half=np.array([.44, .375]), center_local=np.array([.30, 0.]),
        rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
        sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5., resolution=.05),
        clearance=np.ones((201, 201)))
    field.pose_values = MethodType(planner.exact_footprint.pose_values, field)
    yaw = task["start_yaw"]
    target_yaw = task["goal_yaw"]
    start = np.r_[np.asarray(task["start_xy"]) - .30 * np.array([math.cos(yaw), math.sin(yaw)]), yaw]
    target = np.asarray(task["goal_xy"]) - .30 * np.array([math.cos(target_yaw), math.sin(target_yaw)])
    assert start[0] < 0. < target[0]
    section = cross_section_upper_bound(field)
    path, notice = signed.search(field, start, target, .60, math.atan(.60 * .50), guard=.26,
                                 dense_requested_guard=True, work_limit=16000)
    result = {"original_status": row["status"], "signed_search": notice, "cross_section": section,
              "admitted_whole_pose": False}
    if path is None:
        return result
    distance = math.dist(planner.body(path[-1, :3]), task["goal_xy"])
    heading = abs(math.remainder(path[-1, 2] - target_yaw, math.tau))
    clearance = planner.route_clearance(path[:, :3], known, planner.exact_footprint)
    segment_gears = path[1:, 3]
    switches = int(np.count_nonzero(np.diff(segment_gears)))
    admitted = notice["status"] == "GLOBAL_GOAL_PATH" and clearance >= .26 and distance <= .32 and heading <= .10
    result.update(continuous_clearance_m=clearance, terminal_distance_m=distance, terminal_heading_rad=heading,
                  gear_switches=switches, reverse_samples=int(np.count_nonzero(segment_gears < 0.)),
                  admitted_whole_pose=admitted, returned_path=path.tolist())
    return result


def main():
    assert os.sched_getaffinity(0) == {4} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    for name, sha in read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
    planner = load(PLANNER, "phase_v2628_forward_geometry")
    signed = load(EXP / "v855_renewal_worker/task_planner.py", "phase_v2628_original_signed_lattice")
    results = {}
    for label, scope in SCOPES.items():
        row, = [case for case in read(scope / "drive/RESULT.json")["cases"] if case["task"]["task_id"] == label]
        results[label] = screen(row, planner, signed)
    output = OUT / "drive/RESULT.json"
    output.parent.mkdir()
    output.write_text(json.dumps({"completed": True, "cases": results, "formal_assignments_preserved": 8,
                                  "new_physical_steps": 0, "new_formal_assignments": 0, "physical_authority": False},
                                 indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
