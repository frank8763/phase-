"""Audit the archived south tape or capture one never-started reference."""
import hashlib
import math
import os
import sys

import numpy as np

from dispatch import EXP, HERE, LEGACY, ORIGINAL, OUT, QUALIFICATION, ROOT, SOUTH, load


def recover(key):
    assert key == SOUTH and os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        source = base.read(OUT / "SOURCE_READBACK.json")
        for name, digest in source["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        original = ORIGINAL / key / "drive"
        view = OUT / "AUDIT_VIEW"
        view.mkdir()
        for name in ("vehicle", "SIGNED_BLOCKS.jsonl"):
            (view / name).symlink_to(original / name)
        load(HERE / "audit.py", "phase_v2729_saved_audit").verify(view, key)
        drive = OUT / key / "drive"
        drive.mkdir(parents=True)
        for name in ("RECONSTRUCTED_SIGNED_BLOCKS.jsonl", "CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json"):
            (view / name).rename(drive / name)
        for name in ("vehicle", "SIGNED_BLOCKS.jsonl"):
            assert (view / name).is_symlink() and (view / name).readlink() == original / name
            (view / name).unlink()
        view.rmdir()
        outcome = base.read(original / "CAPABILITY_SUMMARY.json")
        replay = base.read(original / "REPLAY.json")
        independent = base.read(original / "INDEPENDENT_AUDIT.json")
        terminal = base.read(drive / "TRAJECTORY_AUDIT.json")
        cause = base.read(drive / "CAUSAL_AUDIT.json")
        assert all(row["passed"] for row in (replay, independent, terminal, cause))
        assert outcome["actual_native"] == replay["replay_native"] == terminal["physical_steps"] == cause["physical_steps"] == 14210
        assert terminal["full_stop_native"] == outcome["stop_native"] == 2200
        assert terminal["bad_contacts"] == independent["bad_contacts"] == outcome["bad_contacts"] == 0
        assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        task = base.read(QUALIFICATION / key / "TASK.json")
        with np.load(original / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
            position = trace["qpos"][-1]
            w, x, y, z = position[3:7]
            yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
            distance = math.dist(position[:2], task["goal_xy"])
            heading = abs(math.remainder(yaw - task["goal_yaw"], math.tau))
            speed = float(np.linalg.norm(trace["qvel"][-1, :2]))
        result = {
            "passed": True, "layout": key, "original_classification": "technical_censor",
            "classification": "strict_arrival" if distance <= .45 and heading <= .15 and speed <= .03 else "other_nonarrival",
            "physical_steps": terminal["physical_steps"], "stop_native": terminal["full_stop_native"],
            "motion_native": outcome["normal_native"], "new_physical_steps": 0, "bad_contacts": 0,
            "terminal_distance_m": distance, "terminal_heading_rad": heading, "terminal_speed_m_s": speed,
            "minimum_clearance_m": outcome["minimum_clearance_m"], "replay_error": 0.,
        }
        base.record.save(drive / "RESULT.json", base.record.transport.encoded(result))


if __name__ == "__main__":
    label, operation = sys.argv[1:]
    if operation == "recover":
        recover(label.replace("-", "_"))
    else:
        assert operation == "capture"
        load(LEGACY / "run.py", "phase_v2729_reference_capture").main()
