"""Evaluate a fixed ten-second extension on the two observed A reference starts."""
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2416_a_extended_wait_geometry"
CASES = ("v2356_crossing_a_visible_reference", "v2362_crossing_a_second_visible_reference")
KEY = "visible_crossing_A"
WAIT = 3000
EXTRA = 1000
STOP = 2200


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def read(path):
    return json.loads(path.read_text())


def actor_at(actor, time):
    periodic = actor["amplitude_m"]*np.sin(actor["omega_rad_s"]*time+actor["phase_rad"])
    return np.asarray(actor["anchor_xy"]) + periodic[:, None]*np.asarray(actor["axis_xy"])


def check(ray, footprint, source):
    root = RUNS / source
    drive = root / KEY / "REFERENCE/drive"
    vehicle = drive / "vehicle"
    setup = read(vehicle / "SETUP.json")
    task = read(root / "TASKS.json")["tasks"][KEY]
    result = read(drive / "RESULT.json")
    assert result["development_pose_arrival"] and result["stop_native"] == STOP
    assert read(drive / "ACTOR_AUDIT.json")["oracle_wait_ticks"] == WAIT
    actor = setup["actor"]
    trace = vehicle / "NATIVE_TRACE.npz"
    hold_end = (WAIT+EXTRA)*setup["dt"]
    with np.load(trace, allow_pickle=False) as saved:
        poses, time, positions = saved["qpos"], saved["time"], saved["mocap_pos"][:, 0, :2]
        witness = float(np.max(abs(actor_at(actor,time)-positions)))
        assert witness <= 1e-7
        old_wait = footprint.clearance(poses[:WAIT], actor_at(actor,time[:WAIT]), actor)
        clock = (WAIT+np.arange(1, EXTRA+1))*setup["dt"]
        stationary = np.repeat(poses[WAIT-1:WAIT], EXTRA, axis=0)
        new_wait = footprint.clearance(stationary, actor_at(actor,clock), actor)
        moved = footprint.clearance(poses[WAIT:], actor_at(actor,time[WAIT:]+EXTRA*setup["dt"]), actor)
    rectangles = np.asarray(setup["known"]["known_rectangles"],np.float32).astype(float)
    circles = np.asarray(setup["known"]["known_circles"],np.float32).astype(float)
    with gzip.open(vehicle / "SENSORS.json.gz","rt") as stream:
        first = np.asarray(json.load(stream)[0]["raw_lidar"])*3.
    actor0 = actor_at(actor, np.array([0.]))[0]
    model = ray.sampled_ranges(task["start_xy"],rectangles,[*circles,[*actor0,actor["radius_m"]]])
    error = float(np.max(abs(model-first)))
    assert error <= 2e-7
    static = ray.sampled_ranges(task["start_xy"],rectangles,circles)
    samples = np.arange(0.,hold_end+.001,.05)
    counts = []
    for p in actor_at(actor,samples):
        ranges = ray.sampled_ranges(task["start_xy"],rectangles,[*circles,[*p,actor["radius_m"]]])
        counts.append(int(np.count_nonzero((static-ranges > .1201) & (ranges > .11) & (ranges < 2.88))))
    counts = np.asarray(counts)
    dynamic = {"original_wait": float(old_wait.min()-.002), "added_wait": float(new_wait.min()-.002),
               "shifted_motion": float(moved[:-STOP].min()-.002), "shifted_stop": float(moved[-STOP:].min()-.002)}
    lower = min(*dynamic.values(),task["nominal_clearance_lower_m"])
    body = {**task,"oracle_wait_s":hold_end,"nominal_clearance_lower_m":lower}
    possible = lower >= .18 and result["normal_native"]+EXTRA <= task["normal_native_cap"]
    return {"source": source,"new_reference_eligible":possible,"geometry_lower_m":lower,
            "actor_mocap_error_m":witness,"parent_start_ray_error_m":error,"actor_margins_m":dynamic,
            "original_strong_scan_opportunities":int(np.count_nonzero(counts[samples<=30.])),
            "extra_strong_scan_opportunities":int(np.count_nonzero(counts[samples>30.])),
            "new_reference_task":body,
            "source_trajectory_sha256":hashlib.sha256(trace.read_bytes()).hexdigest()}


def main():
    assert os.sched_getaffinity(0) == {4}
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    pid = os.getpid()
    stat = Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()[19]
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    (OUT / "OWNED_CHILD").write_text(f"phase-v2416-a-wait-geometry {pid} {stat} {boot}\n")
    ray = load(EXP / "v2355_crossing_a_visible_start/screen.py")
    footprint = load(EXP / "v2370_b_phase_reference_geometry/screen.py")
    rows = [check(ray,footprint,source) for source in CASES]
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"cases":rows,"new_physical_steps":0,"new_formal_tasks":0},stream,indent=2,allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
