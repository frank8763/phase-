"""Split the sealed north offset decision for an arrival-discordant pair."""

from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from dispatch import EXP, HERE, OUT, ROOT, OVERRIDES, load


def reconstruct(base, plan, observe):
    drive = ROOT / plan["drive"]
    original = drive / "DECISIONS.jsonl"
    rows, counters = [], []
    auditor = load(EXP / "v2719_north_mid_commitment/audit.py", "phase_v2843_saved_tape")

    def bound_load(path, name=None):
        if path != HERE / "run.py":
            return load(path, name)
        pair = load(EXP / "v2748_north_offset_dynamic_paired_transfer/run.py", name)
        modules = pair.modules

        def observed_modules():
            static, capture, worker, environment = modules()
            counters.append(observe(worker.committed, 3800, plan["certificates"], False, rows))
            return static, capture, worker, environment

        pair.modules = observed_modules
        return pair

    auditor.load = bound_load
    with TemporaryDirectory(dir=OUT, prefix="saved-tape-") as folder:
        view = Path(folder)
        for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", "vehicle"):
            (view / name).symlink_to(drive / name)
        auditor.audit(view, OVERRIDES, plan["method"])
        assert (view / "RECONSTRUCTED_DECISIONS.jsonl").read_bytes() == original.read_bytes()
        assert base.read(view / "TRAJECTORY_AUDIT.json") == base.read(drive / "TRAJECTORY_AUDIT.json")
    assert counters == [plan["certificates"]]
    result = base.read(drive / "RESULT.json")
    assert result["classification"] == plan["recorded_disposition"] and result["stop_native"] == 2200
    assert result["passed"] and result["bad_contacts"] == result["replay_error"] == 0
    archived = [json.loads(line) for line in original.read_bytes().splitlines()]
    candidates = {d["motion_native"]: d for d in archived if d["kind"] == "candidate" and d["native"] == 3800}
    assert sorted(candidates) == sorted(row["motion_native"] for row in rows)
    for row in rows:
        candidate = candidates[row["motion_native"]]
        assert candidate["proof"] == row["proof"] and candidate["goal_progress_m"] >= .005
    return {"method": plan["method"], "recorded_disposition": result["classification"], "rows": rows,
            "matched_original_decision_sha256": sha256(original.read_bytes()).hexdigest(),
            "reconstruction_calls": counters[0]}


def main():
    assert sys.argv[1:] == ["saved", "screen"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, digest in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        observe = load(EXP / "v2841_staggered_refusal_segments/run.py", "phase_segment_observer").observe
        plans = base.read(OUT / "ASSIGNMENTS.json")
        drive = OUT / "drive"
        drive.mkdir()
        try:
            full, axis = [reconstruct(base, plan, observe) for plan in plans]
            matched = [next(row for row in arm["rows"] if row["motion_native"] == 160) for arm in (full, axis)]
            axis_short = next(row for row in axis["rows"] if row["motion_native"] == 80)
            for key in ("pose_sha256", "controls_sha256", "static_lower_m", "legal"):
                assert matched[0]["proof"][key] == matched[1]["proof"][key], key
            assert matched[0]["proof"]["admitted"] and not matched[1]["proof"]["admitted"]
            assert axis_short["proof"]["admitted"]
            result = {"full": full, "axis": axis, "matched_160": matched, "axis_80": axis_short,
                      "native": 3800, "new_vehicle_steps": 0, "new_native_queries": 0,
                      "new_physical_replay_steps": 0, "new_formal_assignments": 0}
            base.record.save(drive / "RESULT.json", base.record.transport.encoded(result))
        except Exception as error:
            base.record.save(drive / "FAILURE.json", base.record.transport.encoded({"error": repr(error)}))
            raise


if __name__ == "__main__":
    main()
