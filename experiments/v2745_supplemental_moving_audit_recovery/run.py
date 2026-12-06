"""Audit the saved south tape and supply the missing clearance summary."""
import hashlib
import math
import os
import subprocess
import sys

import numpy as np

from dispatch import EXP, HERE, ORIGINAL, OUT, PRIOR, ROOT, SOUTH, load


worker = load(EXP / ORIGINAL.name / "run.py", "phase_v2745_original_worker")
bind, execute, WAIT, STOP = worker.bind, worker.execute, worker.WAIT, worker.STOP
original_modules = worker.modules
METHOD = "SUPPLEMENTAL-DYNAMIC-REFERENCE"


def trace_clearance(trace):
    clearance = float(trace["clearance"].min())
    assert math.isfinite(clearance) and clearance >= .15
    return clearance


def modules():
    driver, dense, fixed, geometry = original_modules()
    original_write = driver.pilot.write

    def write(path, value):
        if path.name == "CAPABILITY_SUMMARY.json":
            with np.load(path.parent / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
                assert len(trace["clearance"]) == value["recorded_native"]
                value = {**value, "minimum_clearance_m": trace_clearance(trace)}
        original_write(path, value)

    driver.pilot.write = write
    return driver, dense, fixed, geometry


def recover(key):
    assert key == SOUTH and os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")
        for name, digest in manifest["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        original = ORIGINAL / key / "drive"
        task = base.read(PRIOR / key / "TASK.json")
        summary = base.read(original / "CAPABILITY_SUMMARY.json")
        replay = base.read(original / "REPLAY.json")
        with np.load(original / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
            count = len(trace["clearance"])
            clearance = trace_clearance(trace)
            position, velocity = trace["qpos"][-1], trace["qvel"][-1]
        assert count == summary["actual_native"] == summary["recorded_native"] == replay["replay_native"] == 6695
        assert summary["stop_native"] == STOP and summary["bad_contacts"] == 0 and "minimum_clearance_m" not in summary
        assert replay["passed"] and replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        drive = OUT / key / "drive"
        drive.mkdir(parents=True)
        base.record.save(drive / "CAPABILITY_SUMMARY.json",
                         base.record.transport.encoded({**summary, "minimum_clearance_m": clearance}))
        for name in ("REPLAY.json", "SOURCE_MANIFEST.json"):
            base.record.save(drive / name, (original / name).read_bytes())
        links = [drive / name for name in ("vehicle", "REFERENCE_CERTIFICATES.jsonl")]
        for link in links:
            link.symlink_to(original / link.name)
        try:
            subprocess.run([sys.executable, "-B", str(EXP / "v2281_strong_common_comparison/independent_audit.py"),
                            str(drive), METHOD], check=True)
            subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), key], check=True)
        finally:
            for link in links:
                assert link.is_symlink() and link.readlink() == original / link.name
                link.unlink()
        independent = base.read(drive / "INDEPENDENT_AUDIT.json")
        trajectory = base.read(drive / "TRAJECTORY_AUDIT.json")
        assert independent["passed"] and trajectory["passed"] and trajectory["full_stop_native"] == STOP
        assert trajectory["fault"] is None and independent["minimum_clearance_m"] == clearance
        reason = trajectory["termination"]
        q0, q1, q2, q3 = position[3:7]
        yaw = math.atan2(2 * (q0 * q3 + q1 * q2), 1 - 2 * (q2 * q2 + q3 * q3))
        distance = math.dist(position[:2], task["goal_xy"])
        heading = abs(math.remainder(yaw - task["goal_yaw"], math.tau))
        speed = float(np.linalg.norm(velocity[:2]))
        arrived = distance <= .45 and heading <= .15 and speed <= .03
        state = "strict_arrival" if arrived else "safety_refusal" if "REFUSED" in reason else "other_nonarrival"
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({
            "passed": True, "condition": key, "classification": state, "original_classification": "technical_censor",
            "termination": reason, "physical_steps": count, "new_physical_steps": 0,
            "movement_native": summary["normal_native"] - WAIT, "matched_physical_stop_history": WAIT, "stop_native": STOP,
            "terminal_distance_m": distance, "heading_error_rad": heading, "terminal_speed_m_s": speed,
            "minimum_clearance_m": clearance, "bad_contacts": 0, "replay_error": 0.,
        }))


if __name__ == "__main__":
    label, operation = sys.argv[1:]
    if operation == "recover":
        recover(label.replace("-", "_"))
    else:
        assert operation == "capture" and label.replace("-", "_") != SOUTH
        worker.modules = modules
        worker.main()
