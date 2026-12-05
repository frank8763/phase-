"""Screen the unchanged registered offsets on both the ideal and measured reference path."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2370_b_phase_reference_geometry"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def dump(path, obj):
    with path.open("x") as stream:
        json.dump(obj, stream, indent=2, allow_nan=False)
        stream.write("\n")


def clearance(poses, actor, spec):
    _, _, _, w, x, y, z = poses[:, :7].T
    yaw = np.arctan2(2*(w*z+x*y), 1-2*(y*y+z*z))
    dx, dy = (actor-poses[:, :2]).T
    c, s = np.cos(yaw), np.sin(yaw)
    local = np.column_stack((c*dx+s*dy, -s*dx+c*dy))
    excess = abs(local)-np.array([.44, .375])
    return np.linalg.norm(np.maximum(excess, 0), axis=1) + np.minimum(excess.max(axis=1), 0) - spec["radius_m"]


def shifted_trace(registered, pose, time, mocap, motion):
    def actor_at(clock, phase):
        offset = motion["amplitude_m"]*np.sin(motion["omega_rad_s"]*clock+phase)
        return np.asarray(motion["anchor_xy"])+offset[:, None]*np.asarray(motion["axis_xy"])

    baseline_phase = registered[0]["reference_task"]["phase"] - registered[0]["phase_shift_s"]*motion["omega_rad_s"]
    actor_error = float(np.max(abs(actor_at(time, baseline_phase)-mocap)))
    assert actor_error <= 1e-7 and np.allclose(np.diff(time), .01, atol=1e-10, rtol=0.)
    assert len(time) >= 2500+2200
    ticks = np.rint(time*100).astype(int)
    hold = ticks <= 2500
    assert np.count_nonzero(hold) == 2500
    checks = []
    for item in registered:
        task = item["reference_task"]
        offset = item["phase_shift_s"]
        wait_ticks = round(task["oracle_wait_s"]*100)
        wait_time = np.arange(1, wait_ticks+1)*.01
        wait_pose = pose[np.minimum(np.arange(wait_ticks), 2499)]
        wait_margin = float(clearance(wait_pose, actor_at(wait_time, task["phase"]), motion).min()-.002)
        move_and_stop = clearance(pose[~hold], actor_at(time[~hold]-offset, task["phase"]), motion)-.002
        moving_margin = float(move_and_stop[:-2200].min())
        final_stop_margin = float(move_and_stop[-2200:].min())
        minimum = min(wait_margin, moving_margin, final_stop_margin)
        checks.append({**item, "archived_pose_actor_lower_m": minimum, "archived_wait_lower_m": wait_margin,
                       "archived_motion_lower_m": moving_margin, "archived_full_stop_lower_m": final_stop_margin,
                       "eligible_for_physical_reference": item["screen"]["geometrically_eligible"] and minimum >= .18})
    return checks, actor_error


def main():
    assert os.sched_getaffinity(0) == {4}
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    pid = os.getpid()
    ticks = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    (OUT / "OWNED_CHILD").write_text(f"phase-v2370-b-phase-geometry {pid} {ticks} {boot}\n")
    ideal = load(ROOT / "experiments/v2369_b_phase_screen/screen.py")
    ideal.OUT = OUT / "IDEAL"
    (ideal.OUT / "drive").mkdir(parents=True)
    ideal.main()
    bracket = json.loads((ideal.OUT / "drive/RESULT.json").read_text())
    plan = bracket["registered_conditions"]
    trace = ideal.VEHICLE / "NATIVE_TRACE.npz"
    with np.load(trace, allow_pickle=False) as data:
        checks, max_error = shifted_trace(plan, data["qpos"], data["time"], data["mocap_pos"][:, 0, :2],
                                          plan[0]["reference_task"]["actor"])
    dump(OUT / "drive/RESULT.json", {"registered_conditions": checks, "parent_mocap_error_m": max_error,
         "source_trace_sha256": hashlib.sha256(trace.read_bytes()).hexdigest(), "new_physical_steps": 0, "new_formal_tasks": 0})


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
