"""Check the original geometric planner at both measured RP-CCR stops."""
import hashlib
import json
import math
import os
from types import SimpleNamespace

import numpy as np

from dispatch import OUT, PARENT, PLANNER, ROOT, ROOTS, TASKS, load


def read(path):
    return json.loads(path.read_bytes())


def search(phase, native, planner):
    drive = PARENT / f"{phase}-rp-ccr/drive"
    setup = read(drive / "vehicle/SETUP.json")
    known = setup["known"]
    field = SimpleNamespace(half=np.asarray([.44, .375]), center_local=np.asarray([.30, 0.]),
                            rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
                            sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
    with np.load(drive / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as archive:
        assert len(archive["qpos"]) == native
        w, x, y, z = archive["qpos"][-1, 3:7]
        yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
        body = archive["qpos"][-1, :2]
        speeds = archive["qvel"][-50:]
        assert np.linalg.norm(speeds[:, :2], axis=1).max() <= .03 and abs(speeds[:, 5]).max() <= .03
        assert np.max(abs(archive["ctrl"][-1, setup["actuator_ids"][2:]])) <= 1e-10
    task = read(TASKS / f"horizontal_{phase}_limit/TASK.json")
    distance = read(drive / "RESULT.json")["terminal_distance_m"]
    assert abs(math.dist(body, task["goal_xy"]) - distance) <= 1e-10
    for name in ("path", "frame", "path_length_m", "continuous_static_clearance_lower_m"):
        task.pop(name, None)
    task.update(start_xy=body.tolist(), start_yaw=yaw, start_goal_distance_m=distance)
    path = planner.search(task, field, known)
    return {"root_native": native, "measured_body": [*body, yaw], "forward_search": path}


def main():
    assert os.sched_getaffinity(0) == {4} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    for name, sha in read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
    planner = load(PLANNER, "phase_v2625_original_forward_lattice")
    assert planner.FLOOR == .26
    results = {phase: search(phase, native, planner) for phase, native in ROOTS.items()}
    output = OUT / "drive/RESULT.json"
    output.parent.mkdir()
    output.write_text(json.dumps({
        "completed": True, "geometry_floor_m": planner.FLOOR, "phases": results,
        "new_physical_steps": 0, "new_formal_assignments": 0, "physical_authority": False,
    }, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
