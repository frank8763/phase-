"""Complete the delayed-arm saved audit without running the vehicle."""
import json
import math
import os
import sys

from dispatch import ANCHOR, CASE, EXP, OUT, PHYSICAL, PHYSICAL_CODE, ROOT, load


def main():
    assert sys.argv[1:] == ["saved", "audit"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    sys.path.insert(0, str(PHYSICAL_CODE))
    recorded_policy = load(PHYSICAL_CODE / "run.py")
    recorded_policy.OUT = PHYSICAL
    old_dispatch = load(PHYSICAL_CODE / "dispatch.py")
    auditor = load(EXP / "v2458_a_second_start_audit_recovery/run.py")
    fixture = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks
    auditor.OUT = OUT
    reference = ANCHOR / CASE / "REFERENCE/drive/vehicle"
    delayed = PHYSICAL / CASE / "NAVIGATE/drive/vehicle"
    active = ANCHOR / "active" / CASE / "NAVIGATE/drive/vehicle"
    with locks():
        proof = recorded_policy.ref.read(OUT / "SOURCE_READBACK.json")
        assert all(recorded_policy.dense.online.branch.sha(ROOT / name) == digest
                   for name, digest in proof["files"].items())
        recorded_policy.configure()
        result = auditor.audit_arm(recorded_policy, fixture, exact, PHYSICAL.name, reference)
        late, early = (old_dispatch.actual_pose(source / "NATIVE_TRACE.npz", 4000) for source in (delayed, active))
        distance = math.dist(late[:2], early[:2])
        heading = abs(math.remainder(late[2] - early[2], math.tau))
        log = active.parent / "ACTIVE_OBSERVATION.jsonl"
        previous, = [row for line in log.read_text().splitlines()
                     if (row := json.loads(line))["action"] == "FINISH" and row["native"] == 4000]
        (OUT / "drive").mkdir()
        recorded_policy.dense.online.branch.write(OUT / "drive/RESULT.json", {
            "passed": True, "new_physical_steps": 0, "new_formal_tasks": 0, "delayed_arm": result,
            "active_arm_terminal": recorded_policy.ref.read(active.parent / "RESULT.json"),
            "active_arm_decision": previous,
            "actual_decision_pose_match": {"native_tick": 4000, "delayed": late, "active": early,
                                          "distance_m": distance, "heading_rad": heading,
                                          "matched": distance <= .04 and heading <= .035},
        })


if __name__ == "__main__":
    main()
