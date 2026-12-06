"""Audit the archived record without occupying the historical `run` import name."""
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from dispatch import ASSETS, AUDITS, DRIVE, EXP, KEY, OUT, PRIOR, ROOT, load


def load_audit():
    source = EXP / PRIOR.name
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", "phase_v2681_original_dispatch")
        capture = load(source / "run.py", "phase_v2681_original_capture")
        return capture.bind(KEY, "audit.py", "phase_v2682_signed_reference_audit")
    finally:
        sys.modules["dispatch"] = previous


def main():
    assert sys.argv[1:] == ["east", "audit"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        output = OUT / "drive"
        output.mkdir()
        try:
            audit = load_audit()
            sys.modules["dispatch"] = audit.runner.common.physical
            with TemporaryDirectory(dir=OUT) as temporary:
                view = Path(temporary)
                (view / "vehicle").mkdir()
                for name in ASSETS:
                    (view / "vehicle" / name).symlink_to(DRIVE / "vehicle" / name)
                journal = DRIVE / "SIGNED_BLOCKS.jsonl"
                (view / journal.name).symlink_to(journal)
                audit.main(view)
                for name in AUDITS:
                    (view / name).rename(output / name)

            outcome = json.loads(journal.read_text().splitlines()[-1])
            replay, physical = (base.read(DRIVE / name) for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json"))
            causal, trajectory = (base.read(output / name) for name in AUDITS[:2])
            assert outcome["kind"] == "terminal" and all(row["passed"] for row in (replay, physical, causal, trajectory))
            assert replay["replay_native"] == physical["actual_native"] == causal["physical_steps"] == outcome["physical_steps"]
            task = base.read(audit.runner.SCOPE.parents[1] / "TASK.json")
            with np.load(DRIVE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
                q = trace["qpos"][-1]
                yaw = math.atan2(2 * (q[3] * q[6] + q[4] * q[5]), 1 - 2 * (q[5] ** 2 + q[6] ** 2))
                distance = math.dist(q[:2], task["goal_xy"])
                heading = abs(math.remainder(yaw - task["goal_yaw"], math.tau))
                speed = float(np.linalg.norm(trace["qvel"][-1, :2]))
            classification = outcome["classification"]
            if outcome["termination"] == "schedule_complete" and distance <= .45 and heading <= .15 and speed <= .03:
                classification = "strict_arrival"
            result = {"passed": True, "layout": KEY, "original_classification": "technical_censor",
                      "audited_observed_classification": classification, "observed_outcome": outcome,
                      "terminal_distance_m": distance, "terminal_heading_rad": heading, "terminal_speed_m_s": speed,
                      "minimum_clearance_m": physical["minimum_clearance_m"], "bad_contacts": physical["bad_contacts"],
                      "new_physical_steps": 0, "new_replay_steps": 0, "new_solver_calls": 0, "new_formal_assignments": 0}
            base.record.save(output / "RESULT.json", base.record.transport.encoded(result))
        except Exception as error:
            base.record.save(output / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_physical_steps": 0, "new_solver_calls": 0}))
            raise


if __name__ == "__main__":
    main()
