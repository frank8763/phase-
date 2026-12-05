"""Apply the same causal auditor to recovered short and new physical legs."""
import fcntl
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

from run import BATCH, ROOT, entry, paired


def audit(scope, pair):
    if (scope / "LONG_CERTIFICATE.json").is_file():
        exact = entry.load("phase_v2375_exact", entry.MODULES / "v2372_b_allocator_exact_audit/audit.py")
        return exact.check_long(scope, pair)
    short = entry.load("phase_v2375_short", entry.MODULES / "v2368_b_prospective_pair/audit.py")
    return short.check_short(scope, pair)


def recover_short(pair):
    assert os.sched_getaffinity(0) == {2}
    proof = pair.ref.read(BATCH / "SOURCE_READBACK.json")
    assert all(pair.online.branch.sha(ROOT / name) == digest for name, digest in proof["files"].items())
    scope = ROOT / "runs/v2373_b_shifted_phase_execution/minus4/visible_crossing_B/SHORT/drive"
    read = pair.ref.read
    assert read(scope / "FAILURE.json")["actual_native"] == 5955
    assert all(read(scope / f"{name}.json")["passed"] for name in ("REPLAY", "INDEPENDENT_AUDIT"))
    summary = read(scope / "CAPABILITY_SUMMARY.json")
    task = read(pair.OUT / "CANDIDATE_TASKS.json")["tasks"][pair.KEY]
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for name, digest in read(BATCH / "ACTUAL_INPUTS.json").items():
            assert pair.online.branch.sha(ROOT / name) == digest, name
        causal = audit(scope, pair)
        assert causal["passed"] and causal["parked"]
        last = next(line for line in reversed((scope / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()) if line)
        final_decision = json.loads(last)
        assert final_decision["selected"] == "RESERVED_BRAKE"
        assert final_decision["native_tick"]+final_decision["applied_native"] == summary["actual_native"]
        assert final_decision["recovery_origin_after"] == summary["normal_native"]
        with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
            q, v = trace["qpos"][-1], trace["qvel"][-1]
            speed = float(np.linalg.norm(v[:2]))
            distance = math.dist(q[:2], task["goal_xy"])
            assert distance > .45 and speed <= .03
            terminal = {"actual_native": len(trace["qpos"]), "normal_native": summary["normal_native"],
                        "stop_native": summary["stop_native"], "goal_distance_m": distance,
                        "development_pose_arrival": False, "termination": "RESERVED_STOP_EXHAUSTED",
                        "minimum_actual_clearance_m": float(trace["clearance"].min()), "bad_contacts": summary["bad_contacts"],
                        "final_translation_speed_m_s": speed}
    pair.online.branch.write(BATCH / "RECOVERY/drive/RESULT.json", {"passed": True, "original_technical_censor_preserved": True,
        "recovered_causal_audit": causal, "recorded_short_endpoint": terminal, "new_physical_steps": 0, "new_formal_tasks": 0})


if __name__ == "__main__":
    scope = Path(sys.argv[1])
    pair = paired(scope.parents[2].name)
    report = audit(scope, pair)
    pair.online.branch.write(scope / "TRAJECTORY_AUDIT.json", report)
    assert report["passed"]
