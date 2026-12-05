"""Verify pair identity and the actual difference from the original wide forecast arm."""
import fcntl


def main(run, case):
    old = run.BASELINE / case / run.KEY / "LONG/drive"
    current = run.entry.OUT / run.KEY / "DENSE/drive"
    read = run.ref.read
    for scope in (old, current):
        assert all(read(scope / f"{audit}.json")["passed"] for audit in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"))
    cert = current / "LONG_CERTIFICATE.json"
    action = read(cert) if cert.is_file() else None
    trigger = action["native_tick"] if action else None
    equality = run.load("phase_v2390_exact_measured_pair", run.modules / "v2372_b_allocator_exact_audit/audit.py")
    with (run.ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        run.ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        prefix = equality.compare_traces(old, current, read, trigger)
    run.online.branch.write(run.entry.OUT / "PAIR/drive/RESULT.json", {"passed": True, "shared_prefix": prefix,
         "selected_dense_certificate": action, "arms": {"original_long": read(old / "RESULT.json"),
         "dense_goal_aware": read(current / "RESULT.json")}, "old_arm_not_reexecuted": True, "new_formal_tasks": 0})
