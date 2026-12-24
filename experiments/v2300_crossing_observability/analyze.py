"""Score the unmodified causal actor tracker on the two observed references."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2300_crossing_observability"
CROSSINGS = ROOT / "runs/v2299_visible_crossing_reference"
STATIC = ROOT / "runs/v2291_comparison_development"
WORKER = ROOT / "experiments/v855_renewal_worker"
sys.path.insert(0, str(WORKER))
from motion_evaluator import check_forecast
from motion_tracker import Tracker, capsule_constraints
from union_belief import clearance


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_scans(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def measured_rays(scan):
    values = np.asarray(scan["ranges"], dtype=float)
    assert values.shape == (32,) and np.isfinite(values).all()
    angles = float(scan["yaw"]) + np.arange(32) * (2 * np.pi / 32)
    hits = (values > .05) & (values < 3. - .06 - 1e-5)
    return np.column_stack((
        np.repeat([scan["xy"]], hits.sum(), axis=0),
        np.cos(angles[hits]), np.sin(angles[hits]), values[hits],
        np.full(hits.sum(), .06), np.full(hits.sum(), .02),
    ))


def read_pose_rows(directory):
    with np.load(directory / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as native:
        q = native["qpos"]
    yaw = np.arctan2(2 * (q[:, 3] * q[:, 6] + q[:, 4] * q[:, 5]),
                     1 - 2 * (q[:, 5] ** 2 + q[:, 6] ** 2))
    return np.column_stack((q[:, :2], yaw))


def score_crossing(name, rect, circ):
    receipt = ROOT / "runs" / f"phase-v2299-{name.lower().replace('_', '-')}-20261205-transport"
    remote = json.loads((receipt / "REMOTE_CLOSURE.json").read_text())
    directory = CROSSINGS / name / "REFERENCE/drive"
    file = directory / "vehicle/SENSORS.json.gz"
    scans = load_scans(file)
    for audit in ("REPLAY", "INDEPENDENT_AUDIT", "TRACE_AUDIT", "ACTOR_AUDIT"):
        assert json.loads((directory / f"{audit}.json").read_text())["passed"]
    result = json.loads((directory / "RESULT.json").read_text())
    configuration = json.loads((directory / "vehicle/SETUP.json").read_text())["actor"]
    poses = read_pose_rows(directory)
    times = np.arange(329) * .01
    footprint = SimpleNamespace(half=np.array([.44, .375]), center_local=np.zeros(2))
    tracker = Tracker()
    rows = []
    for scan in scans:
        tick, time = scan["native_tick"], scan["time"]
        rays = measured_rays(scan)
        if tracker.bounds is None and not capsule_constraints(rays, rect, circ)[2]:
            rows.append({"native_tick": tick, "time": time, "mode": "UNTRACKED",
                         "certified_unknown_rays": 0})
            continue
        try:
            _, estimate = tracker.update_rays(rays, rect, circ, time)
        except (AssertionError, RuntimeError) as exc:
            rows.append({"native_tick": tick, "time": time, "mode": "TRACKER_REJECTED",
                         "reason": str(exc)})
            break
        # The truth and future measured robot poses are evaluation inputs only.
        forecast = check_forecast(configuration, estimate)
        trajectory = poses[tick-1:tick+328] if tick else np.vstack(
            [np.r_[scan["xy"], scan["yaw"]], poses[:328]])
        assert len(trajectory) == len(times)
        bound = float(np.min(clearance(footprint, trajectory, estimate["outer_state_cells"], times)))
        rows.append({
            "native_tick": tick, "time": time, "mode": "TRACKED",
            "certified_unknown_rays": estimate["certified_unknown_rays"],
            "observation_age_s": estimate["age_s"], "coverage_pass": forecast["passed"],
            "position_excess_m": forecast["maximum_future_center_union_excess_m"],
            "current_joint_excess": forecast["current_joint_position_velocity_excess"],
            "sampled_dynamic_clearance_lower_m": bound,
        })
    tracked = [row for row in rows if row["mode"] == "TRACKED"]
    observed = [row for row in tracked if row["certified_unknown_rays"] > 0]
    violations = [row for row in tracked if not row["coverage_pass"]]
    return {
        "task": name, "source_release_id": remote["release_id"], "scans_sha256": digest(file),
        "scans": len(scans), "untracked_frames": sum(row["mode"] == "UNTRACKED" for row in rows),
        "tracked_frames": len(tracked), "observed_frames": len(observed),
        "first_causal_hit_s": observed[0]["time"] if observed else None,
        "evaluator_first_actor_hit_s": (result["first_actor_detection"] or {}).get("sim_time"),
        "maximum_observation_age_s": max((row["observation_age_s"] for row in tracked), default=None),
        "coverage_violations": len(violations),
        "maximum_position_excess_m": max((row["position_excess_m"] for row in tracked), default=None),
        "future_reference_frames_with_150mm_dynamic_lower_bound": sum(
            row["sampled_dynamic_clearance_lower_m"] >= .15 for row in tracked),
        "tracker_rejection": rows[-1] if rows[-1]["mode"] == "TRACKER_REJECTED" else None,
        "rows": rows,
    }


def main():
    assert os.sched_getaffinity(0) == {4}
    known = json.loads((WORKER / "KNOWN_FIELD.json").read_text())
    rect, circ = known["known_rectangles"], known["known_circles"]
    negative = {}
    for name in ("open_straight", "open_turn"):
        file = STATIC / name / "REFERENCE/drive/vehicle/SENSORS.json.gz"
        scans = load_scans(file)
        negative[name] = {"scans_sha256": digest(file), "frames": len(scans),
                          "unknown_positive_frames": sum(
                              bool(capsule_constraints(measured_rays(scan), rect, circ)[2])
                              for scan in scans)}
    results = [score_crossing(f"visible_crossing_{name}", rect, circ) for name in ("A", "B")]
    for row in results:
        data = row.pop("rows")
        with (OUT / f"{row['task']}_FRAMES.jsonl").open("x") as stream:
            for frame in data:
                stream.write(json.dumps(frame, allow_nan=False) + "\n")
    with (OUT / "RESULT.json").open("x") as stream:
        json.dump({"physical_steps": 0, "formal_task": False,
                   "negative_controls": negative, "results": results}, stream,
                  indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
