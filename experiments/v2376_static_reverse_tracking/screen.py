"""Measure the four pose combinations on the archived full static routes."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = ROOT / "runs/v2330_static_terminal_alignment"
OUT = ROOT / "runs/v2376_static_reverse_tracking"
FLOOR = .24353421020226934
ROUTES = ("west_east_aligned", "east_west_aligned")
sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
from exact_footprint import pose_values


def read(path):
    return json.loads(path.read_text())


def body_center(poses):
    return .3*np.column_stack((np.cos(poses[:, 2]), np.sin(poses[:, 2])))


def first_crossing(values):
    low = np.flatnonzero(values < FLOOR)
    return {"minimum_m": float(values.min()), "first_below_native": int(low[0]+1) if len(low) else None,
            "native_steps_below_threshold": len(low)}


def screen(name, task):
    scope = PARENT / name / "REFERENCE/drive"
    vehicle = scope / "vehicle"
    terminal = read(scope / "RESULT.json")
    assert terminal["development_pose_arrival"] and terminal["stop_native"] == 2200
    assert all(read(scope / f"{item}.json")["passed"] for item in ("REPLAY", "INDEPENDENT_AUDIT"))
    known = read(vehicle / "SETUP.json")["known"]
    field = SimpleNamespace(half=np.array([.44, .375]), center_local=np.zeros(2),
        rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
        sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
    trace = vehicle / "NATIVE_TRACE.npz"
    with np.load(trace, allow_pickle=False) as saved:
        q = saved["qpos"]
        w, x, y, z = q[:, 3:7].T
        heading = np.arctan2(2*(w*z+x*y), 1-2*(y*y+z*z))
        actual = np.column_stack((q[:, :2], heading))
    assert len(actual) == terminal["actual_native"]
    route = np.asarray(task["path"])
    rear = actual[:, :2]-body_center(actual)
    nearest = np.concatenate([(np.linalg.norm(block[:, None]-route[None, :, :2], axis=2)).argmin(axis=1)
                              for block in np.array_split(rear, 48)])
    plan = route[nearest].copy()
    plan[:, :2] += body_center(plan)
    center_plan = np.column_stack((plan[:, :2], actual[:, 2]))
    yaw_plan = np.column_stack((actual[:, :2], plan[:, 2]))
    variants = {"observed": actual, "planned": plan, "planned_center_observed_heading": center_plan,
                "observed_center_planned_heading": yaw_plan}
    profiles = {name: pose_values(field, value) for name, value in variants.items()}
    worst = int(profiles["observed"].argmin())
    local = actual[worst] - plan[worst]
    local[2] = np.arctan2(np.sin(local[2]), np.cos(local[2]))
    return {"task": name, "physical_native": len(actual), "archive_trace_sha256": hashlib.sha256(trace.read_bytes()).hexdigest(),
            "profiles": {key: first_crossing(values) for key, values in profiles.items()},
            "observed_worst_native": worst+1, "observed_worst_pose": actual[worst].tolist(),
            "corresponding_planned_pose": plan[worst].tolist(), "pose_error_at_observed_minimum": local.tolist(),
            "same_tick_clearance_m": {key: float(values[worst]) for key, values in profiles.items()}}


def main():
    assert os.sched_getaffinity(0) == {4}
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    pid = os.getpid()
    ticks = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    (OUT / "OWNED_CHILD").write_text(f"phase-v2376-static-tracking {pid} {ticks} {boot}\n")
    tasks = read(PARENT / "TASKS.json")["tasks"]
    result = {"prediction_threshold_m": FLOOR, "rows": [screen(name, tasks[name]) for name in ROUTES],
              "geometry_only": True, "new_physical_steps": 0, "new_formal_tasks": 0}
    (OUT / "drive/RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
