"""Check exact short forward entry primitives before the original lattice."""
import hashlib
import json
import math
import os
from types import SimpleNamespace

import numpy as np

from dispatch import DIAGNOSIS, ENTRY_LENGTHS, MEASURED_END, OUT, PLANNER, ROOT, ROOT_DRIVE, TASK, load


def read(path):
    return json.loads(path.read_bytes())


def main():
    assert os.sched_getaffinity(0) == {4} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    for name, sha in read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name

    planner = load(PLANNER, "phase_v2621_original_forward_lattice")
    assert planner.FLOOR == .26
    setup = read(ROOT_DRIVE / "vehicle/SETUP.json")
    known = setup["known"]
    field = SimpleNamespace(half=np.asarray([.44, .375]), center_local=np.asarray([.30, 0.]),
                            rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
                            sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
    with np.load(ROOT_DRIVE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as archive:
        assert len(archive["qpos"]) == MEASURED_END
        w, x, y, z = archive["qpos"][-1, 3:7]
        yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
        body = archive["qpos"][-1, :2]
        speeds = archive["qvel"][-50:]
        assert np.linalg.norm(speeds[:, :2], axis=1).max() <= .03 and abs(speeds[:, 5]).max() <= .03
        assert np.max(abs(archive["ctrl"][-1, setup["actuator_ids"][2:]])) <= 1e-10

    task = read(TASK)
    terminal_distance = read(ROOT_DRIVE / "RESULT.json")["terminal_distance_m"]
    assert abs(math.dist(body, task["goal_xy"]) - terminal_distance) <= 1e-10
    for name in ("path", "frame", "path_length_m", "continuous_static_clearance_lower_m"):
        task.pop(name, None)
    task.update(start_xy=body.tolist(), start_yaw=yaw, start_goal_distance_m=terminal_distance)
    original = read(DIAGNOSIS / "drive/RESULT.json")
    assert original["root_native"] == MEASURED_END
    assert all(row["expanded"] == 1 for row in original["routes_by_guidance_floor_m"].values())
    rear = np.r_[body - .3 * np.array([math.cos(yaw), math.sin(yaw)]), yaw]
    trials, chosen = [], None
    # Verify the full footprint of the entry and the complete concatenated route.
    for length in ENTRY_LENGTHS:
        for curvature in planner.CURVES:
            row = {"entry_distance_m": length, "curvature_per_m": float(curvature), "status": "unexecuted"}
            trials.append(row)
            if chosen is not None:
                continue
            offset = np.linspace(0., length, math.ceil(length / .02) + 1)
            yaw_path = rear[2] + curvature * offset
            if curvature == 0.:
                x = rear[0] + offset * math.cos(rear[2])
                y = rear[1] + offset * math.sin(rear[2])
            else:
                x = rear[0] + (np.sin(yaw_path) - math.sin(rear[2])) / curvature
                y = rear[1] + (math.cos(rear[2]) - np.cos(yaw_path)) / curvature
            primitive = np.column_stack((x, y, yaw_path))
            clearance = planner.route_clearance(primitive, known, planner.exact_footprint)
            row["entry_clearance_m"] = clearance
            if clearance < planner.FLOOR:
                row["status"] = "ENTRY_REJECTED"
                continue
            new = {**task, "start_xy": planner.body(primitive[-1]).tolist(), "start_yaw": float(yaw_path[-1])}
            forward = planner.search(new, field, known)
            row.update(status=forward["status"], expanded=forward.get("expanded", 0))
            if forward["status"] != "PLANNED_FULL_POSE":
                continue
            route = np.asarray(forward["task"]["path"])
            np.testing.assert_allclose(primitive[-1], route[0], rtol=0., atol=1e-12)
            combined = np.vstack((primitive, route[1:]))
            clearance = planner.route_clearance(combined, known, planner.exact_footprint)
            row["full_clearance_m"] = clearance
            if clearance < planner.FLOOR:
                row["status"] = "JOIN_REJECTED"
                continue
            chosen = {**row, "continuous_static_clearance_lower_m": clearance,
                      "task": {**task, "path": combined.tolist(), "frame": "rear_axle"},
                      "planned_end_goal_distance_m": forward["planned_end_goal_distance_m"]}
    output = OUT / "drive/RESULT.json"
    output.parent.mkdir()
    output.write_text(json.dumps({
        "completed": True, "root_native": MEASURED_END, "measured_body": [*body, yaw],
        "geometry_floor_m": planner.FLOOR, "entry_trials": trials, "chosen_forward_route": chosen,
        "new_physical_steps": 0, "new_formal_assignments": 0,
        "physical_authority": False,
    }, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
