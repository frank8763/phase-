"""Audit the sealed positive trajectory or run the original unused negative."""
import hashlib
import math
import os
import subprocess
import sys

import numpy as np

from dispatch import EXP, HERE, NEGATIVE, ORIGINAL, OUT, POSITIVE, PRIOR, ROOT, load


capture = load(HERE / "reference_capture.py", "staggered_reference_capture")
WAIT, STOP = capture.WAIT, capture.STOP
bind, modules, execute = capture.bind, capture.modules, capture.execute


def recover():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    old = ORIGINAL / POSITIVE / "drive"
    drive = OUT / POSITIVE / "drive"
    drive.mkdir(parents=True)
    with base.locks():
        for name, digest in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        try:
            summary = base.read(old / "CAPABILITY_SUMMARY.json")
            replay = base.read(old / "REPLAY.json")
            assert replay["passed"] and replay["replay_native"] == summary["actual_native"] == 5885
            assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == replay["contact_mismatched_ticks"] == 0
            assert summary["stop_native"] == STOP and "minimum_clearance_m" not in summary
            reset = base.read(PRIOR / POSITIVE / "REFERENCE/drive/RESULT.json")
            task = base.read(PRIOR / POSITIVE / "TASK.json")
            with np.load(old / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
                assert len(trace["qpos"]) == len(trace["qvel"]) == len(trace["clearance"]) == summary["actual_native"]
                clearance = min(reset["initial_actual_clearance_m"], float(trace["clearance"].min()))
                q = trace["qpos"][-1]
                speed = float(np.linalg.norm(trace["qvel"][-1, :2]))
                yaw = math.atan2(2 * (q[3] * q[6] + q[4] * q[5]), 1 - 2 * (q[5]**2 + q[6]**2))
            assert clearance >= .15 and speed <= .03
            distance = math.dist(q[:2], task["goal_xy"])
            heading = abs(math.remainder(yaw - task["goal_yaw"], math.tau))
            summary["minimum_clearance_m"] = clearance
            base.record.save(drive / "CAPABILITY_SUMMARY.json", base.record.transport.encoded(summary))
            for name in ("REPLAY.json", "SOURCE_MANIFEST.json", "REFERENCE_CERTIFICATES.jsonl"):
                base.record.save(drive / name, (old / name).read_bytes())
            vehicle = drive / "vehicle"
            vehicle.symlink_to(old / "vehicle", target_is_directory=True)
            try:
                command = [sys.executable, "-B", str(EXP / "v2281_strong_common_comparison/independent_audit.py")]
                subprocess.run([*command, str(drive), summary["method"]], check=True)
                subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), POSITIVE], check=True)
            finally:
                assert vehicle.is_symlink() and vehicle.readlink() == old / "vehicle"
                vehicle.unlink()
            trajectory = base.read(drive / "TRAJECTORY_AUDIT.json")
            assert trajectory["passed"] and trajectory["termination"] == "MOTION_CERTIFICATE_REFUSED" and not trajectory["fault"]
            assert distance > .45
            result = {"passed": True, "condition": POSITIVE, "original_classification": "technical_censor",
                      "classification": "safety_refusal", "termination": trajectory["termination"], "physical_steps": 5885,
                      "new_physical_steps": 0, "movement_native": summary["normal_native"] - WAIT, "stop_native": STOP,
                      "terminal_distance_m": distance, "heading_error_rad": heading,
                      "terminal_speed_m_s": speed, "minimum_clearance_m": clearance, "bad_contacts": 0,
                      "replay_error": 0.}
            base.record.save(drive / "RESULT.json", base.record.transport.encoded(result))
        except Exception as error:
            base.record.save(drive / "FAILURE.json", base.record.transport.encoded(
                {"stage": "saved_audit", "error": f"{type(error).__name__}: {error}", "new_physical_steps": 0}))
            raise


if __name__ == "__main__":
    label, stage = sys.argv[1:]
    key = label.replace("-", "_")
    if stage == "recover":
        assert key == POSITIVE
        recover()
    else:
        assert key == NEGATIVE and stage == "capture"
        capture.main()
