"""Score the reserved route using only measurements through each actual east stop."""
import gzip
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import EXP, KEY, OUT, PATH, PREVIOUS, ROOT, STOP_ROOTS, load


def main():
    assert sys.argv[1:] == ["east-refuge", "screen"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    dense = load(EXP / "v2390_dense_causal_prospective/run.py")
    matches = load(EXP / "v2564_vertical_stopped_suffix_windows/run.py", "east_reserved_stop_geometry")
    shared = matches.shared
    axis = load(EXP / "v2547_vertical_dynamic_native_zero/horizontal_axis.py")
    periodic = load(EXP / "v2361_crossing_periodic_constraint_tube/tube.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    import policy

    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        drive = PREVIOUS / KEY / "drive"
        actual = base.read(drive / "RESULT.json")
        folder = drive / "vehicle"
        setup = base.read(folder / "SETUP.json")
        public = {name: setup[name] for name in ("known", "actuator_ids", "limits", "slew_per_second", "dt")}
        assert setup["known"] == base.read(PATH / "vehicle/SETUP.json")["known"] and setup["dt"] == shared.DT
        field = policy.Gate(public).footprint
        clearance = policy.motion_tracker.paired_rectangle_clearance
        reference = PATH / "vehicle"
        reference_result = base.read(PATH / "RESULT.json")
        with np.load(reference / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
            reference / "INITIAL_STATE.npz", allow_pickle=False,
        ) as start:
            q = trace["qpos"]
            assert len(q) == reference_result["actual_native"] and reference_result["stop_native"] == shared.STOP
            assert np.allclose(trace["time"], np.arange(1, len(q) + 1) * shared.DT, atol=1e-10, rtol=0.)
            path = shared.poses(np.vstack((start["state"][1:1 + q.shape[1]], q)))
        normal = len(path) - 1 - shared.STOP
        with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
            packets = json.load(stream)
        with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
            pose, speeds, times = shared.poses(trace["qpos"]), trace["qvel"], trace["time"]
        assert len(times) == actual["actual_native"]
        assert [row["native_tick"] for row in packets] == list(range(0, len(times) + 1, 5))

        rows = []
        for tick in STOP_ROOTS:
            if tick > len(times):
                rows.append({"actual_stopped_native": tick, "classification": "unexecuted"})
                continue
            landmark = packets[tick // 5]
            stationary = pose[tick - 1]
            assert times[tick - 1] == landmark["time"] and np.array_equal(stationary[:2], landmark["xy"])
            assert np.linalg.norm(speeds[tick - 50:tick, :2], axis=1).max() <= .03
            index = int(np.argmin(np.linalg.norm(path[1:normal + 1, :2] - stationary[:2], axis=1))) + 1
            suffix = path[index:]
            actor = axis.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
            first, history, fault = matches.phase_history(actor, packets[:tick // 5 + 1])
            live = actor if fault is None else axis.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
            clock = landmark["time"]
            ages = np.arange(shared.WAIT_SECONDS * shared.TICKS_PER_SECOND + len(suffix)) * shared.DT
            static = (policy.pose_values(field, suffix) - shared.GEOMETRY_PADDING,
                      float(policy.pose_values(field, stationary[None])[0] - shared.GEOMETRY_PADDING))
            arms = shared.hull(live, history, clock, ages, periodic, policy.union_belief)
            results = {name: shared.score(box, suffix, stationary, field, clearance, static)
                       for name, box in arms.items()}
            for name, box in arms.items():
                shared.audit(results[name], box, KEY, tick, clock, ages, suffix, {}, setup["actor"], exact.actor_at)
            rows.append({
                "actual_stopped_native": tick, "actual_pose": stationary.tolist(),
                "classification": "geometry_measured_root_screen", "nearest_reference_native": index,
                "start_pose_delta_m": math.dist(stationary[:2], suffix[0, :2]),
                "suffix_moving_native": len(suffix) - 1 - shared.STOP, "suffix_stop_native": shared.STOP,
                "causal_first_track_native": first, "causal_history_frames": len(history),
                "tracking_fault": fault, "methods": results,
            })
            print(tick, {name: value.get("causal_candidates_verified_for_coverage", [])
                         for name, value in results.items()}, flush=True)
        report = OUT / "drive/RESULT.json"
        report.parent.mkdir()
        report.write_text(json.dumps({"passed": True, "threshold_m": shared.FLOOR, "roots": rows,
                                      "new_physical_steps": 0, "new_formal_outcomes": 0},
                                     separators=(",", ":"), allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
