"""Independently reconstruct the original causal evidence from its saved tape."""
import hashlib
import json
import math
import os
import sys
from tempfile import TemporaryDirectory
from pathlib import Path

import numpy as np

from dispatch import EXP, HERE, OUT, PRIOR, ROOT, load


def main():
    assert sys.argv[1:] == ["saved", "capture"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    arm = PRIOR / "positive-rp-ccr/drive"
    label = "north_staggered_opening_negative_offset_positive_axis_limit"
    with base.locks():
        source = base.read(OUT / "SOURCE_READBACK.json")
        for name, digest in source["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        auditor = load(EXP / "v2719_north_mid_commitment/audit.py", "phase_v2825_saved_root_audit")

        def bound_load(path, name=None):
            if path == HERE / "run.py":
                path = EXP / "v2748_north_offset_dynamic_paired_transfer/run.py"
            return load(path, name)

        auditor.load = bound_load
        output = OUT / "drive"
        output.mkdir()
        with TemporaryDirectory(dir=OUT, prefix="audit-view-") as folder:
            view = Path(folder)
            for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", "vehicle"):
                (view / name).symlink_to(arm / name)
            auditor.audit(view, label, "RP-CCR")
            for name in ("RECONSTRUCTED_DECISIONS.jsonl", "TRAJECTORY_AUDIT.json"):
                (view / name).rename(output / name)
        terminal = json.loads((arm / "DECISIONS.jsonl").read_bytes().splitlines()[-1])
        assert terminal["classification"] == "safety_refusal" and terminal["stop_native"] == 2200
        task = base.read(auditor.ZERO / label / "TASK.json")
        with np.load(arm / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
            pose = trace["qpos"][-1]
        result = {**terminal, "phase": label, "method": "RP-CCR", "original_classification": "technical_censor",
                  "terminal_distance_m": math.dist(pose[:2], task["goal_xy"]),
                  "new_vehicle_steps": 0, "new_physical_replay_steps": 0,
                  "new_native_proposals": 0, "new_navigation_assignments": 0}
        base.record.save(output / "RESULT.json", base.record.transport.encoded(result))


if __name__ == "__main__":
    main()
