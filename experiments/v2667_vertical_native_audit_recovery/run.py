"""Reconstruct the captured native decisions with an isolated module identity."""
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from dispatch import ASSETS, DRIVE, EXP, OUT, PRIOR, ROOT, load


def load_capture():
    source = EXP / PRIOR.name
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", "phase_v2666_frozen_dispatch")
        return load(source / "run.py", "phase_v2666_frozen_capture")
    finally:
        sys.modules["dispatch"] = previous


def audit_record(capture, source, output, phase, method):
    audit = capture.scoped(EXP / capture.TRANSFER.name, "engine.py").audit_engine(phase)
    runner = audit.runner
    sys.modules["dispatch"] = runner.common.physical
    with (source / "NATIVE_REPLIES.jsonl").open() as stream:
        def query(vehicle, packet, route, attempt):
            row = json.loads(stream.readline())
            assert row["native"] == vehicle.count and row["attempt"] == attempt
            assert row["route_index"] == route["cursor"]
            assert row["observation_sha256"] == capture.identity(packet)
            return row["response"]

        def reconstruct(vehicle, setup, modules, journal, authority):
            return capture.execute(vehicle, setup, modules, journal, phase, method, runner.worker, query, authority)

        runner.execute = reconstruct
        with TemporaryDirectory(dir=OUT) as temporary:
            view = Path(temporary)
            (view / "vehicle").mkdir()
            for name in ASSETS:
                (view / "vehicle" / name).symlink_to(source / "vehicle" / name)
            (view / "TRACKING_BLOCKS.jsonl").symlink_to(source / "TRACKING_BLOCKS.jsonl")
            audit.main(view)
            assert not stream.readline()
            for name in ("CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json", "RECONSTRUCTED_TRACKING_BLOCKS.jsonl"):
                (view / name).rename(output / name)


def main():
    assert sys.argv[1:] == ["east-rpp", "audit"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for path, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        capture = load_capture()
        output = OUT / "recovery/drive"
        output.mkdir(parents=True)
        try:
            audit_record(capture, DRIVE, output, "east", "RPP")
            trace_audit = base.read(output / "CAUSAL_AUDIT.json")
            replay = base.read(DRIVE / "REPLAY.json")
            physical = base.read(DRIVE / "INDEPENDENT_AUDIT.json")
            assert replay["passed"] and physical["passed"] and trace_audit["passed"]
            assert replay["replay_native"] == physical["actual_native"] == trace_audit["physical_steps"]
            outcome = json.loads((DRIVE / "TRACKING_BLOCKS.jsonl").read_text().splitlines()[-1])
            assert outcome["kind"] == "terminal"
            task = base.read(capture.GEOMETRY / "drive/RESULT.json")["phases"]["east"]["forward_search"]["task"]
            with np.load(DRIVE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
                q = trace["qpos"][-1]
                yaw = math.atan2(2 * (q[3] * q[6] + q[4] * q[5]), 1 - 2 * (q[5] ** 2 + q[6] ** 2))
                distance = math.dist(q[:2], task["goal_xy"])
                heading = abs(math.remainder(yaw - task["goal_yaw"], math.tau))
                speed = float(np.linalg.norm(trace["qvel"][-1, :2]))
            base.record.save(output / "RESULT.json", base.record.transport.encoded({
                "passed": True, "original_classification": "technical_censor", "observed_outcome": outcome,
                "physical_steps": physical["actual_native"], "terminal_distance_m": distance,
                "terminal_heading_error_rad": heading, "terminal_speed_m_s": speed,
                "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"],
                "new_physical_steps": 0, "new_solver_calls": 0, "new_formal_assignments": 0}))
        except Exception as error:
            base.record.save(output / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_physical_steps": 0, "new_solver_calls": 0}))
            raise


if __name__ == "__main__":
    main()
