"""Audit the already recorded B feedback arms and score their physical endpoints."""
import json
import math
import os
import sys

import numpy as np

from dispatch import ARMS, CASE, EXP, HERE, OUT, PHYSICAL, ROOT, SITE, load


def main():
    assert sys.argv[1:] == ["saved", "audit"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    parent = load(EXP / "v2475_b_native_feedback_live/run.py")
    parent.standard.OUT = PHYSICAL
    parent.scoped(SITE)
    independent = load(HERE / "prefix_audit.py")
    independent.run = parent
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks
    results = {}
    with locks():
        proof = parent.ref.read(OUT / "SOURCE_READBACK.json")
        assert all(parent.online.branch.sha(ROOT / name) == sha for name, sha in proof["files"].items())
        task = parent.ref.read(PHYSICAL / SITE / "CANDIDATE_TASKS.json")["tasks"][CASE]
        for arm in ARMS:
            scope = PHYSICAL / SITE / CASE / arm / "drive"
            output = OUT / arm
            output.mkdir()
            causal = independent.audit(scope, output)
            assert causal["passed"]
            parent.online.branch.write(output / "TRAJECTORY_AUDIT.json", causal)
            values = parent.ref.read(scope / "CAPABILITY_SUMMARY.json")
            terminal = json.loads((scope / "NATIVE_DECISIONS.jsonl").read_text().splitlines()[-1])
            assert terminal["technical"] is None
            with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
                q, v = trace["qpos"][-1], trace["qvel"][-1]
                yaw = math.atan2(2*(q[3]*q[6]+q[4]*q[5]), 1-2*(q[5]**2+q[6]**2))
                distance = math.dist(q[:2], task["goal_xy"])
                heading = abs(math.remainder(yaw-task["goal_yaw"], math.tau))
                speed = float(np.linalg.norm(v[:2]))
            arrival = distance <= .45 and heading <= .15 and speed <= .03
            if arrival:
                label = "arrival"
            elif terminal["reason"] == "B_NATIVE_COMMON_HORIZON":
                label = "safe_horizon"
            else:
                label = "safety_refusal"
            prefix = parent.ref.read(output / "PAIR_ENTRY_AUDIT.json")
            results[arm] = {"original_classification": "technical_censor", "recovered_physical_classification": label,
                            "native": values["actual_native"], "normal": values["normal_native"],
                            "full_stop": values["stop_native"], "minimum_actual_clearance_m": values["minimum_clearance_m"],
                            "bad_contacts": values["bad_contacts"], "final_distance_m": distance,
                            "final_heading_rad": heading, "first_prefix_native": prefix["same_measured_prefix_native"],
                            "wall_clock_mismatch_rows": prefix["recorder_wall_clock_mismatch_rows"],
                            "termination": terminal["reason"]}
    (OUT / "drive").mkdir()
    parent.online.branch.write(OUT / "drive/RESULT.json", {
        "passed": True, "arms": results, "new_physical_steps": 0, "new_formal_tasks": 0,
    })


if __name__ == "__main__":
    main()
