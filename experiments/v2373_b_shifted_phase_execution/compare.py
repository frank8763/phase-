"""Compare qualified arm outcomes and the measured common causal prefix."""
import fcntl
import importlib.util


def main(pair):
    path = pair.ROOT / "experiments/v2372_b_allocator_exact_audit/audit.py"
    spec = importlib.util.spec_from_file_location("phase_v2373_pair_evidence", path)
    evidence = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(evidence)
    read = pair.ref.read
    arms = {method: pair.OUT / pair.KEY / method / "drive" for method in ("SHORT", "LONG")}
    summaries = {}
    for method, scope in arms.items():
        checks = ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT")
        assert all(read(scope / f"{audit}.json")["passed"] for audit in checks)
        result = read(scope / "RESULT.json")
        keys = ("actual_native", "normal_native", "stop_native", "development_pose_arrival", "termination",
                "goal_distance_m", "minimum_actual_clearance_m", "bad_contacts", "final_translation_speed_m_s")
        summaries[method] = {key: result[key] for key in keys}
    cert = arms["LONG"] / "LONG_CERTIFICATE.json"
    trigger = read(cert)["native_tick"] if cert.is_file() else None
    with (pair.ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        pair.ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        prefix = evidence.compare_traces(arms["SHORT"], arms["LONG"], read, trigger)
    pair.online.branch.write(pair.OUT / "PAIR/drive/RESULT.json", {"passed": True, "paired_prefix": prefix,
        "causal_trigger_native": trigger, "arms": summaries, "new_formal_tasks": 0})
