"""Search forward once from the actual fully braked rear-axle state."""
import hashlib
import json
import math
import os
from types import SimpleNamespace

import numpy as np

from dispatch import GEOMETRY, MEASURED_END, OUT, PLANNER, ROOT, ROOT_DRIVE, TASK, load


def read(path):
    return json.loads(path.read_bytes())


def main():
    assert os.sched_getaffinity(0) == {4} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    for name, sha in read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name

    planner = load(PLANNER, "phase_v2614_original_forward_lattice")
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
        qvel = archive["qvel"][-50:]
        assert np.linalg.norm(qvel[:, :2], axis=1).max() <= .03 and abs(qvel[:, 5]).max() <= .03
        assert np.max(abs(archive["ctrl"][-1, setup["actuator_ids"][2:]])) <= 1e-10
    rear = np.r_[body - .30 * np.array([math.cos(yaw), math.sin(yaw)]), yaw]
    actual = read(ROOT_DRIVE / "RESULT.json")
    np.testing.assert_allclose(rear, actual["actual_terminal_rear_pose"], rtol=0., atol=1e-12)
    nominal = read(GEOMETRY / "drive/RESULT.json")["chosen_signed_route"]
    task = read(TASK)
    assert abs(math.dist(body, task["goal_xy"]) - actual["terminal_distance_m"]) <= 1e-10
    for name in ("path", "frame", "path_length_m", "continuous_static_clearance_lower_m"):
        task.pop(name, None)
    task.update(start_xy=body.tolist(), start_yaw=yaw, start_goal_distance_m=actual["terminal_distance_m"])
    result = planner.search(task, field, known)
    if result["status"] == "PLANNED_FULL_POSE":
        np.testing.assert_allclose(result["task"]["path"][0], rear, rtol=0., atol=1e-12)
    output = OUT / "drive/RESULT.json"
    output.parent.mkdir()
    output.write_text(json.dumps({
        "completed": True, "root_native": MEASURED_END, "measured_rear_pose": rear.tolist(),
        "measured_join_position_error_m": actual["actual_join_position_error_m"],
        "measured_join_heading_error_rad": actual["actual_join_yaw_error_rad"],
        "original_hypothetical_clearance_m": nominal["complete_static_lower_m"],
        "forward_search": result, "static_floor_m": planner.FLOOR, "physical_authority": False,
        "new_physical_steps": 0, "new_formal_assignments": 0,
    }, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
