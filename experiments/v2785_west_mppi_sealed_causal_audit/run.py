"""Reconstruct causal authority from the independently replayed west tape."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import DRIVE, EXP, OUT, PHASE, ROOT, load


class AuditView:
    def __truediv__(self, member):
        if member in {"TRAJECTORY_AUDIT.json", "RECONSTRUCTED_DECISIONS.jsonl"}:
            return OUT / "drive" / member
        return DRIVE / member


def recover(base):
    config_dir = EXP / DRIVE.parents[1].name
    original = sys.modules["dispatch"]
    sys.path.insert(1, str(config_dir))
    try:
        config = load(config_dir / "dispatch.py", "v2784_audit_config")
        sys.modules["dispatch"] = config
        verifier = load(EXP / "v2719_north_mid_commitment/audit.py", "v2785_causal_verifier")
        verifier.HERE = config.ORIGINAL
        verifier.audit(AuditView(), PHASE, "MPPI")
    finally:
        sys.modules["dispatch"] = original
        sys.path.remove(str(config_dir))
    output = OUT / "drive"
    audit = base.read(output / "TRAJECTORY_AUDIT.json")
    assert audit["passed"] and audit["matched_prefix_native"] == 7525 and audit["complete_stop_native"] == 2200
    terminal = json.loads((DRIVE / "DECISIONS.jsonl").read_text().splitlines()[-1])
    assert terminal["kind"] == "terminal" and terminal["physical_steps"] == 11245
    assert terminal["classification"] == "safety_refusal" and terminal["stop_native"] == 2200
    with np.load(DRIVE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        pose = trace["qpos"][-1]
    task = base.read(config.ZERO / PHASE / "TASK.json")
    yaw = math.atan2(2 * (pose[3] * pose[6] + pose[4] * pose[5]), 1 - 2 * (pose[5]**2 + pose[6]**2))
    result = {"passed": True, "original_disposition": "technical_censor", "audited_terminal": terminal,
              "terminal_distance_m": math.dist(pose[:2], task["goal_xy"]),
              "terminal_heading_error_rad": abs(math.remainder(yaw - task["goal_yaw"], math.tau)),
              "new_vehicle_steps": 0, "new_physical_replay_steps": 0, "new_native_queries": 0,
              "new_formal_assignments": 0}
    base.record.save(output / "RESULT.json", base.record.transport.encoded(result))


if __name__ == "__main__":
    assert sys.argv[1:] == ["saved", "audit"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, digest in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        output = OUT / "drive"
        output.mkdir()
        try:
            recover(base)
        except Exception as error:
            base.record.save(output / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0, "new_physical_replay_steps": 0,
            }))
            raise
