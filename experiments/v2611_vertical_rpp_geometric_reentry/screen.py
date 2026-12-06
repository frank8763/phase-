"""Compare direct forward search with a bounded geometric retreat seed."""
import hashlib
import json
import math
import os
from types import SimpleNamespace

import numpy as np

from dispatch import CURVATURES, DISTANCES, OUT, PLANNER, ROOT, ROOT_DRIVE, TASK, load


def read(path):
    return json.loads(path.read_bytes())


def reverse_arc(start, distance, curvature):
    signed = -np.linspace(0., distance, math.ceil(distance / .02) + 1)
    heading = start[2] + curvature * signed
    if curvature == 0.:
        x = start[0] + signed * math.cos(start[2])
        y = start[1] + signed * math.sin(start[2])
    else:
        x = start[0] + (np.sin(heading) - math.sin(start[2])) / curvature
        y = start[1] - (np.cos(heading) - math.cos(start[2])) / curvature
    return np.column_stack((x, y, heading))


def main():
    assert os.sched_getaffinity(0) == {4} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    for name, sha in read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
    planner = load(PLANNER, "phase_2611_original_forward_lattice")
    known = read(ROOT_DRIVE / "vehicle/SETUP.json")["known"]
    field = SimpleNamespace(half=np.asarray([.44, .375]), center_local=np.asarray([.30, 0.]),
                            rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
                            sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
    with np.load(ROOT_DRIVE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as archive:
        assert len(archive["qpos"]) == 15515
        w, x, y, z = archive["qpos"][-1, 3:7]
        yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
        xy = archive["qpos"][-1, :2]
        qvel = archive["qvel"][-50:]
        assert np.linalg.norm(qvel[:, :2], axis=1).max() <= .03 and abs(qvel[:, 5]).max() <= .03
    previous = read(ROOT_DRIVE / "RESULT.json")
    task = read(TASK)
    assert abs(math.dist(xy, task["goal_xy"]) - previous["terminal_distance_m"]) <= 1e-10
    for name in ("path", "frame", "path_length_m", "continuous_static_clearance_lower_m"):
        task.pop(name, None)
    task.update(start_xy=xy.tolist(), start_yaw=yaw)
    start = np.r_[xy - .30 * np.array([math.cos(yaw), math.sin(yaw)]), yaw]
    direct = planner.search(task, field, known)
    trials, chosen = [], None
    for length in DISTANCES:
        for curvature in CURVATURES:
            row = {"distance_m": length, "curvature_per_m": curvature, "status": "unexecuted"}
            trials.append(row)
            if direct["status"] == "PLANNED_FULL_POSE" or chosen is not None:
                continue
            reversed_path = reverse_arc(start, length, curvature)
            lower = planner.route_clearance(reversed_path, known, planner.exact_footprint)
            row["reverse_static_clearance_m"] = lower
            if lower < planner.FLOOR:
                row["status"] = "REVERSE_GEOMETRY_REJECTED"
                continue
            seed = reversed_path[-1]
            seeded = {**task, "start_xy": planner.body(seed).tolist(), "start_yaw": float(seed[2])}
            forward = planner.search(seeded, field, known)
            row.update(status=forward["status"], forward=forward)
            if forward["status"] != "PLANNED_FULL_POSE":
                continue
            suffix = np.asarray(forward["task"]["path"])
            assert np.allclose(suffix[0], seed, rtol=0., atol=1e-12)
            combined = np.vstack((reversed_path, suffix[1:]))
            complete_lower = planner.route_clearance(combined, known, planner.exact_footprint)
            row["combined_static_clearance_m"] = complete_lower
            if complete_lower < planner.FLOOR:
                row["status"] = "JOIN_GEOMETRY_REJECTED"
                continue
            chosen = {"reverse_length_m": length, "reverse_curvature_per_m": curvature,
                      "reverse_pose_count": len(reversed_path), "complete_static_lower_m": complete_lower,
                      "goal_distance_m": forward["planned_end_goal_distance_m"],
                      "goal_heading_error_rad": forward["planned_end_heading_error_rad"],
                      "rear_axle_poses": combined.tolist()}
    output = OUT / "drive/RESULT.json"
    output.parent.mkdir()
    output.write_text(json.dumps({"completed": True, "measured_native": 15515, "measured_body": [*xy, yaw],
        "root_goal_distance_m": previous["terminal_distance_m"], "static_floor_m": planner.FLOOR,
        "direct_forward": direct, "reverse_seed_trials": trials, "chosen_signed_route": chosen,
        "physical_authority": False, "new_physical_steps": 0, "new_formal_assignments": 0},
        indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
