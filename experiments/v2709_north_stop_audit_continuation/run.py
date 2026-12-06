"""Audit the saved east trace or execute the unattempted west reference."""
import hashlib
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from audit_stop import original_audit
from dispatch import ASSETS, CODE, EAST, EAST_DRIVE, EXP, HERE, OUT, ROOT, STOP, WEST, load


def main():
    key, stage = sys.argv[1:]
    key = key.replace("-", "_")
    if (key, stage) == (WEST, "measure"):
        capture = load(CODE / "run.py", "phase_v2709_west_capture")
        capture.main()
        return

    assert (key, stage) == (EAST, "audit")
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    drive = OUT / EAST / "REAUDIT/drive"
    with base.locks():
        proof = base.read(OUT / "SOURCE_READBACK.json")
        for name, sha in proof["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        drive.mkdir(parents=True)
        try:
            with TemporaryDirectory(dir=OUT) as temporary:
                view = Path(temporary)
                (view / "vehicle").mkdir()
                for name in ASSETS:
                    (view / "vehicle" / name).symlink_to(EAST_DRIVE / "vehicle" / name)
                (view / "STOP_AUTHORITY.json").symlink_to(EAST_DRIVE / "STOP_AUTHORITY.json")
                original_audit().audit(view, EAST)
                (view / "TRAJECTORY_AUDIT.json").rename(drive / "TRAJECTORY_AUDIT.json")
            physical = base.read(EAST_DRIVE / "INDEPENDENT_AUDIT.json")
            replay = base.read(EAST_DRIVE / "REPLAY.json")
            trajectory = base.read(drive / "TRAJECTORY_AUDIT.json")
            assert all(row["passed"] for row in (physical, replay, trajectory))
            assert replay["replay_native"] == physical["actual_native"] == trajectory["verified_stationary_native"] == STOP
            result = {"passed": True, "condition": key, "original_qualification": "technical_censor",
                      "observed_qualification": "admitted", "verified_original_steps": STOP,
                      "new_physical_steps": 0, "new_formal_outcomes": 0,
                      "minimum_actual_clearance_m": physical["minimum_clearance_m"],
                      "bad_contacts": physical["bad_contacts"]}
            base.record.save(drive / "RESULT.json", base.record.transport.encoded(result))
        except Exception as error:
            base.record.save(drive / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_physical_steps": 0}))
            raise


if __name__ == "__main__":
    main()
