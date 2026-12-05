"""Recover the scoped endpoint and prefix after excluding recorder timestamps."""
import gzip
import hashlib
import json
import math
import os

import numpy as np

from dispatch import EXP, OUT, PARENT, PRIOR_ACTIVE, REFERENCE, ROOT, load


PREFIX = 3000
STOP = 2200


def read_gzip(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def recover(base, arm, task):
    drive = PARENT / arm / "visible_crossing_A/NAVIGATE/drive"
    vehicle = drive / "vehicle"
    old = (PRIOR_ACTIVE / "visible_crossing_A/PEEK/drive/vehicle" if arm == "active" else
           REFERENCE / "visible_crossing_A/REFERENCE/drive/vehicle")
    causal = base.read(drive / "TRAJECTORY_AUDIT.json")
    assert causal["passed"] and causal["full_stop_native"] == STOP
    assert base.read(drive / "REPLAY.json")["passed"] and base.read(drive / "INDEPENDENT_AUDIT.json")["passed"]
    stats = base.read(drive / "CAPABILITY_SUMMARY.json")
    assert stats["recorded_native"] == stats["actual_native"] == causal["actual_native"]
    assert stats["bad_contacts"] == 0 and stats["stop_native"] == STOP
    commands = base.read(vehicle / "BODY_COMMANDS.json")
    before = base.read(old / "BODY_COMMANDS.json")
    assert len(commands) == causal["actual_native"] >= PREFIX and len(before) >= PREFIX
    timestamp_differences = 0
    for actual, archived in zip(commands[:PREFIX], before[:PREFIX], strict=True):
        assert len(actual) == len(archived) == 6 and actual[1:] == archived[1:]
        timestamp_differences += int(actual[0] != archived[0])
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[-STOP:])
    for field, size in (("SENSORS", PREFIX//5+1), ("CONTACTS", PREFIX+1)):
        assert read_gzip(vehicle / f"{field}.json.gz")[:size] == read_gzip(old / f"{field}.json.gz")[:size]
    with np.load(vehicle / "INITIAL_STATE.npz", allow_pickle=False) as original, np.load(
        old / "INITIAL_STATE.npz", allow_pickle=False
    ) as observed:
        assert original.files == observed.files
        reset = {field: original[field] for field in original.files}
        assert all(np.array_equal(reset[field], observed[field]) for field in original.files)
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        old / "NATIVE_TRACE.npz", allow_pickle=False
    ) as original:
        assert trace.files == original.files and len(trace["qpos"]) == len(commands)
        assert all(np.array_equal(trace[field][:PREFIX], original[field][:PREFIX]) for field in trace.files)
        q, v = trace["qpos"][-1], trace["qvel"][-1]
        yaw = math.atan2(2*(q[3]*q[6]+q[4]*q[5]), 1-2*(q[5]**2+q[6]**2))
        distance = math.dist(q[:2], task["goal_xy"])
        heading = abs(math.remainder(yaw-task["goal_yaw"], math.tau))
        speed = float(np.linalg.norm(v[:3]))
        clearance = float(trace["clearance"].min())
        assert clearance >= .15-1e-8 and float(trace["self_margin"].min()) >= -1e-10
    arrival = distance <= .45 and heading <= .15 and speed <= .03
    category = "arrival" if arrival else ("other_nonarrival" if causal["end_reason"] == "CERTIFIED_A_NAVIGATION"
                                          else "safety_refusal")
    log = [json.loads(line) for line in (drive / "ACTIVE_OBSERVATION.jsonl").read_text().splitlines()]
    final = log[-1]
    assert final["action"] == "FINISH" and final["native"] == PREFIX and final["tracking_fault"] is None
    original_censor = (drive / "FAILURE.json").is_file()
    if original_censor:
        assert base.read(drive / "FAILURE.json")["stage"] == "REPLAY_AND_AUDIT" and timestamp_differences == PREFIX
    return {"arm": arm, "original_technical_censor_preserved": original_censor, "recovered_physical_outcome": category,
            "physical_native": len(commands), "stop_native": STOP, "exact_physical_prefix": PREFIX,
            "record_clock_mismatch_rows": timestamp_differences, "terminal_distance_m": distance,
            "terminal_heading_error_rad": heading, "terminal_speed_m_s": speed, "minimum_actual_clearance_m": clearance,
            "live_actor_bound_m": final["certificate"]["actor_m"], "bad_contacts": 0}


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    source = json.loads((OUT / "SOURCE_READBACK.json").read_text())["files"]
    assert all(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha for path, sha in source.items())
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    task = base.read(REFERENCE / "TASKS.json")["tasks"]["visible_crossing_A"]
    with base.locks():
        rows = [recover(base, arm, task) for arm in ("stationary", "active")]
        dirs = [PARENT / row["arm"] / "visible_crossing_A/NAVIGATE/drive/vehicle" for row in rows]
        with np.load(dirs[0] / "INITIAL_STATE.npz", allow_pickle=False) as first, np.load(
            dirs[1] / "INITIAL_STATE.npz", allow_pickle=False
        ) as second:
            assert first.files == second.files and all(np.array_equal(first[field], second[field]) for field in first.files)
        assert read_gzip(dirs[0] / "SENSORS.json.gz")[0] == read_gzip(dirs[1] / "SENSORS.json.gz")[0]
    payload = {"cases": rows, "same_initial_state_and_first_packet": True, "new_physical_steps": 0, "new_formal_tasks": 0}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        stream.write(json.dumps(payload, allow_nan=False, indent=2)+"\n")


if __name__ == "__main__":
    main()
