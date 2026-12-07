"""Observe the motion and braking portions while reconstructing two saved tapes."""

from hashlib import sha256
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from dispatch import EXP, HERE, OUT, ROOT, OVERRIDES, load


def observe(committed, expected_tick, expected_counts, include_witness, rows):
    sequence, brake = committed.sequence_proof, committed.zero_proof
    limit = .24353421020226934
    counts = {"motion": 0, "standalone_brake": 0}

    def track_brake(*args):
        counts["standalone_brake"] += 1
        assert counts["standalone_brake"] <= expected_counts["standalone_brake"]
        return brake(*args)

    def track_sequence(fixed, exact, public, policy, field, origin, bounds, commands):
        counts["motion"] += 1
        assert counts["motion"] <= expected_counts["motion"]
        proof, authority, states = sequence(fixed, exact, public, policy, field, origin, bounds, commands)
        motion = len(commands) - 2200
        witness = origin["native_tick"] == 3290 and motion == 5 and include_witness
        if origin["native_tick"] == expected_tick or witness:
            poses = authority[1]
            lower, upper = bounds
            clearance = policy.motion_tracker.paired_rectangle_clearance(
                field, poses, (lower + upper) / 2, (upper - lower) / 2) - committed.shared.PADDING
            assert len(clearance) == len(commands) + 1
            moving = float(clearance[:motion + 1].min())
            stopping = float(clearance[motion:].min())
            assert min(moving, stopping) == proof["actor_lower_m"]
            rows.append({"native": origin["native_tick"], "motion_native": motion, "stop_native": 2200,
                         "actor_motion_lower_m": moving, "actor_brake_lower_m": stopping,
                         "motion_passed": moving >= limit, "brake_passed": stopping >= limit,
                         "minimum_index": int(clearance.argmin()), "proof": proof})
        return proof, authority, states

    committed.zero_proof = track_brake
    committed.sequence_proof = track_sequence
    return counts


def reconstruct(base, row):
    arm = ROOT / row["drive"]
    reports = ROOT / row["audit_drive"]
    decision = arm / "DECISIONS.jsonl"
    rows, counts = [], []
    auditor = load(EXP / "v2719_north_mid_commitment/audit.py", "phase_v2841_saved_tape")

    def bound_load(path, name=None):
        if path != HERE / "run.py":
            return load(path, name)
        pair = load(EXP / "v2748_north_offset_dynamic_paired_transfer/run.py", name)
        modules = pair.modules

        def observed_modules():
            static, capture, worker, environment = modules()
            counts.append(observe(worker.committed, row["terminal_native"], row["certificates"],
                                  row["method"] == "RP-CCR", rows))
            return static, capture, worker, environment

        pair.modules = observed_modules
        return pair

    auditor.load = bound_load
    with TemporaryDirectory(dir=OUT, prefix="saved-tape-") as folder:
        view = Path(folder)
        for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", "vehicle"):
            (view / name).symlink_to(arm / name)
        auditor.audit(view, OVERRIDES, row["method"])
        assert (view / "RECONSTRUCTED_DECISIONS.jsonl").read_bytes() == decision.read_bytes()
        assert base.read(view / "TRAJECTORY_AUDIT.json") == base.read(reports / "TRAJECTORY_AUDIT.json")
    assert counts == [row["certificates"]]
    expected = [json.loads(raw) for raw in decision.read_bytes().splitlines()]
    terminal = expected[-1]
    assert terminal["termination"] == "no_admitted_rpccr_profile" and terminal["stop_native"] == 2200
    for result in rows:
        original, = [entry for entry in expected if entry["kind"] == "candidate"
                     and entry["native"] == result["native"] and entry["motion_native"] == result["motion_native"]]
        assert original["proof"] == result["proof"] and original["goal_progress_m"] >= .005
    assert sum(item["native"] == row["terminal_native"] for item in rows) == 7
    return {"method": row["method"], "terminal_native": row["terminal_native"], "rows": rows,
            "matched_original_decision_sha256": sha256(decision.read_bytes()).hexdigest(), "reconstruction_calls": counts[0]}


def main():
    assert sys.argv[1:] == ["saved", "screen"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        source = base.read(OUT / "SOURCE_READBACK.json")
        for name, digest in source["files"].items():
            assert sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        plans = base.read(OUT / "ASSIGNMENTS.json")
        drive = OUT / "drive"
        drive.mkdir()
        try:
            full, axis = [reconstruct(base, plan) for plan in plans]
            witness = [next(row for row in arm["rows"] if row["native"] == 3290 and row["motion_native"] == 5)
                       for arm in (full, axis)]
            assert witness[0]["proof"]["pose_sha256"] == witness[1]["proof"]["pose_sha256"]
            assert witness[0]["proof"]["controls_sha256"] == witness[1]["proof"]["controls_sha256"]
            assert witness[0]["proof"]["admitted"] and not witness[1]["proof"]["admitted"]
            result = {"full": full, "axis": axis, "witness_3290": witness, "new_vehicle_steps": 0,
                      "new_native_queries": 0, "new_physical_replay_steps": 0, "new_formal_assignments": 0}
            base.record.save(drive / "RESULT.json", base.record.transport.encoded(result))
        except Exception as error:
            base.record.save(drive / "FAILURE.json", base.record.transport.encoded({"error": repr(error)}))
            raise


if __name__ == "__main__":
    main()
