"""Evaluate extra route clearance from the latest actual west RPP stop."""
import hashlib
import json
import math
import os
from types import SimpleNamespace

import numpy as np

from dispatch import DIAGNOSIS, GUIDANCE_FLOORS, MEASURED_END, OUT, PLANNER, ROOT, ROOT_DRIVE, TASK, load


def read(path):
    return json.loads(path.read_bytes())


def main():
    assert os.sched_getaffinity(0) == {4} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    for name, sha in read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name

    planner = load(PLANNER, "phase_v2620_original_forward_lattice")
    assert planner.FLOOR == GUIDANCE_FLOORS[0]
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
    previous = original["shared_reference_horizons"][str(original["nominal_normal_native"])]
    assert previous["remaining_m"] <= .45 and not previous["proof"]["admitted"]
    routes = {}
    for floor in GUIDANCE_FLOORS:
        planner.FLOOR = floor
        routes[str(floor)] = planner.search(task, field, known)

    output = OUT / "drive/RESULT.json"
    output.parent.mkdir()
    output.write_text(json.dumps({
        "completed": True, "root_native": MEASURED_END, "measured_body": [*body, yaw],
        "previous_tracked_static_lower_m": previous["proof"]["static_lower_m"],
        "routes_by_guidance_floor_m": routes, "new_physical_steps": 0, "new_formal_assignments": 0,
        "physical_authority": False,
    }, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
