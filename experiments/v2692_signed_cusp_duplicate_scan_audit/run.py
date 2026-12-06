"""Run the unchanged signed audit on a view with one identical extra scan removed."""
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from dispatch import ASSETS, AUDITS, DRIVE, EXP, KEY, OUT, PRIOR, ROOT, load


def normalized(path):
    with gzip.open(path, "rt") as stream:
        raw = json.load(stream)
    duplicate, = [index for index, (before, after) in enumerate(zip(raw[:-1], raw[1:]))
                  if before["native_tick"] == after["native_tick"]]
    assert raw[duplicate] == raw[duplicate + 1] and raw[duplicate]["native_tick"] == 5440
    cleaned = [*raw[:duplicate + 1], *raw[duplicate + 2:]]
    assert [row["native_tick"] for row in cleaned] == list(range(0, 8041, 5))
    return len(raw), cleaned


def main():
    assert sys.argv[1:] == ["cusp", "audit"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        output = OUT / "drive"
        output.mkdir()
        try:
            prior = EXP / PRIOR.name
            sys.modules["dispatch"] = load(prior / "dispatch.py", "phase_v2692_original_inputs")
            policy = load(prior / "static_policy.py", "phase_v2692_original_policy")
            audit = policy.frozen_reference("audit.py", "phase_v2692_signed_auditor")
            runner = audit.runner
            sys.modules["dispatch"] = runner.common.physical

            def no_live_reply(*args):
                raise AssertionError("The original archived profile must supply every reply")

            def reconstruct(vehicle, setup, modules, journal, authority):
                return policy.execute(runner, policy.capture_policy(), vehicle, setup, modules, journal, "RP-CCR", no_live_reply, authority)

            runner.execute = reconstruct
            original_sensors = DRIVE / "vehicle/SENSORS.json.gz"
            original_count, packets = normalized(original_sensors)
            with TemporaryDirectory(dir=OUT) as temporary:
                view = Path(temporary)
                (view / "vehicle").mkdir()
                for name in ASSETS:
                    if name != original_sensors.name:
                        (view / "vehicle" / name).symlink_to(DRIVE / "vehicle" / name)
                with gzip.open(view / "vehicle" / original_sensors.name, "wt") as stream:
                    json.dump(packets, stream, separators=(",", ":"), allow_nan=False)
                journal = DRIVE / "SIGNED_BLOCKS.jsonl"
                (view / journal.name).symlink_to(journal)
                audit.main(view)
                for name in AUDITS:
                    (view / name).rename(output / name)

            original_replay = base.read(DRIVE / "REPLAY.json")
            original_physical = base.read(DRIVE / "INDEPENDENT_AUDIT.json")
            causal = base.read(output / "CAUSAL_AUDIT.json")
            assert original_replay["passed"] and original_physical["passed"] and causal["passed"]
            assert original_replay["replay_native"] == original_physical["actual_native"] == causal["physical_steps"] == 8040
            outcome = json.loads(journal.read_text().splitlines()[-1])
            assert outcome["termination"] == "postbrake_continuation_complete"
            common = policy.recovery.old.base
            task = base.read(common.QUALIFICATION / KEY / "TASK.json")
            _, _, route = common.route_legs(task)[1]
            goal, yaw = common.target_for(task, route, False)
            poses = {}
            with np.load(DRIVE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
                for tick in (5440, 8040):
                    q = trace["qpos"][tick - 1]
                    heading = math.atan2(2 * (q[3] * q[6] + q[4] * q[5]), 1 - 2 * (q[5] ** 2 + q[6] ** 2))
                    poses[str(tick)] = {"distance_m": math.dist(q[:2], goal),
                                        "heading_error_rad": abs(math.remainder(heading - yaw, math.tau))}
            base.record.save(output / "RESULT.json", base.record.transport.encoded({"passed": True,
                "original_classification": "technical_censor", "observed_outcome": outcome, "cusp_pose": poses,
                "duplicate_tick": 5440, "original_scan_rows": original_count, "audit_scan_rows": len(packets),
                "original_scan_sha256": hashlib.sha256(original_sensors.read_bytes()).hexdigest(),
                "normalized_scan_payload_sha256": hashlib.sha256(base.record.transport.encoded(packets)).hexdigest(),
                "new_physical_steps": 0, "new_replay_steps": 0, "new_solver_calls": 0, "new_formal_assignments": 0}))
        except Exception as error:
            base.record.save(output / "FAILURE.json", base.record.transport.encoded({"error": f"{type(error).__name__}: {error}"}))
            raise


if __name__ == "__main__":
    main()
