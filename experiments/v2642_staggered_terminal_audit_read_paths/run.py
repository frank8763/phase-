"""Independently complete the existing V2639 record with no vehicle steps."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from pathlib import PurePath

from dispatch import EXP, OUT, REFERENCE, ROOT, load


class AuditPaths:
    def __init__(self, output):
        self.output = output

    def __truediv__(self, name):
        if PurePath(name).parts[0] in ("vehicle", "SIGNED_BLOCKS.jsonl"):
            return REFERENCE / name
        return self.output / name


def main():
    assert sys.argv[1:] == ["saved", "audit"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        source = EXP / "v2639_staggered_signed_terminal_physical"
        current = sys.modules["dispatch"]
        try:
            sys.modules["dispatch"] = load(source / "dispatch.py")
            continuation = load(source / "run.py", "v2639_frozen_continuation")
            audit = continuation.parent_module("audit.py")
        finally:
            sys.modules["dispatch"] = current
        continuation.continue_reference(audit.runner)
        drive = OUT / "drive"
        drive.mkdir()
        routed = AuditPaths(drive)
        assert routed / "vehicle/SETUP.json" == REFERENCE / "vehicle/SETUP.json"
        assert routed / "vehicle" == REFERENCE / "vehicle"
        assert routed / "SIGNED_BLOCKS.jsonl" == REFERENCE / "SIGNED_BLOCKS.jsonl"
        assert routed / "RECONSTRUCTED_SIGNED_BLOCKS.jsonl" == drive / "RECONSTRUCTED_SIGNED_BLOCKS.jsonl"
        audit.main(routed)

        for name in ("CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json"):
            proof = base.read(drive / name)
            assert proof["passed"] and proof["physical_steps"] == 21315
        original = base.read(REFERENCE / "FAILURE.json")
        physical = base.read(REFERENCE / "CAPABILITY_SUMMARY.json")
        replay = base.read(REFERENCE / "REPLAY.json")
        assert original["physical_steps"] == physical["recorded_native"] == replay["replay_native"] == 21315
        assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        assert base.read(REFERENCE / "INDEPENDENT_AUDIT.json")["passed"]
        task = base.read(audit.runner.NATIVE / "staggered_partition/TASK.json")
        with np.load(REFERENCE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
            x, y, yaw = audit.runner.committed.shared.poses(trace["qpos"][-1:])[0]
            speed = float(np.linalg.norm(trace["qvel"][-1, :2]))
        distance = math.dist((x, y), task["goal_xy"])
        heading = abs(math.remainder(yaw - task["goal_yaw"], math.tau))
        terminal = json.loads((REFERENCE / "SIGNED_BLOCKS.jsonl").read_text().splitlines()[-1])
        assert terminal["kind"] == "terminal" and terminal["physical_steps"] == 21315
        assert terminal["termination"] == "schedule_complete"
        assert terminal["executed_gears"][-1] == {"gear": -1, "motion_native": 320, "stop_native": 2200}
        arrived = distance <= .45 and heading <= .15 and speed <= .03
        result = {"passed": True, "classification": "strict_arrival" if arrived else "other_nonarrival",
                  "terminal_distance_m": distance, "terminal_heading_rad": heading, "terminal_speed_m_s": speed,
                  "inherited_physical_steps": 21315, "inherited_exact_replay": 21315,
                  "minimum_clearance_m": physical["minimum_clearance_m"], "bad_contacts": physical["bad_contacts"],
                  "original_audit_entry_failure_retained": True, "new_physical_steps": 0,
                  "new_replay_steps": 0, "new_formal_assignments": 0}
        base.record.save(drive / "RESULT.json", base.record.transport.encoded(result))


if __name__ == "__main__":
    main()
