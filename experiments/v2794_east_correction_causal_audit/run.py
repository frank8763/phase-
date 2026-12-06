"""Run the frozen causal audit with an unambiguous fixture import."""
import hashlib
import json
import os
import sys

import numpy as np

from dispatch import ANCHOR, EXP, OUT, PRIOR, ROOT, load


class AuditView:
    def __truediv__(self, name):
        if name in ("RECONSTRUCTED_SIGNED_BLOCKS.jsonl", "CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json"):
            return OUT / "drive" / name
        return PRIOR / "drive" / name


def audit(base):
    first = sys.modules["dispatch"]
    try:
        source = EXP / PRIOR.name
        config = load(source / "dispatch.py", "sealed_east_correction_config")
        sys.modules["dispatch"] = config
        fixture = load(source / "run.py", "sealed_east_correction_fixture")
        static = fixture.configure_static()
    finally:
        sys.modules["dispatch"] = first
    assert sys.modules.get("run") is not fixture
    capture = static.capture_policy()
    verifier = static.frozen_reference("audit.py", "sealed_east_independent_audit")
    runner = verifier.runner
    sys.modules["dispatch"] = runner.common.physical
    metrics = {}
    with (ANCHOR / "NATIVE_REPLIES.jsonl").open() as replies:
        def query(vehicle, packet, route, attempt):
            row = json.loads(replies.readline())
            assert row["native"] == vehicle.count and row["attempt"] == attempt
            assert row["route_index"] == route["cursor"] and row["observation_sha256"] == static.observation_hash(packet)
            return row["response"]

        def reconstruct(vehicle, setup, environment, journal, authority):
            earlier = static.execute(runner, capture, vehicle, setup, environment, journal, "RP-CCR", query, authority)
            assert not replies.readline()
            outcome = fixture.correction(runner, vehicle, setup, environment, journal, earlier, authority)
            task = base.read(config.QUALIFICATION / config.CASE / "TASK.json")
            distance, heading = runner.pose(vehicle, task["goal_xy"], task["goal_yaw"])
            speed = float(np.linalg.norm(vehicle.d.qvel[:2]))
            metrics.update(terminal_distance_m=distance, terminal_heading_rad=heading, terminal_speed_m_s=speed,
                           audited_classification="strict_arrival" if distance <= .45 and heading <= .15 and speed <= .03 else "other_nonarrival")
            return outcome

        runner.execute = reconstruct
        verifier.main(AuditView())
    output = OUT / "drive"
    causal, trajectory = (base.read(output / (n + ".json")) for n in ("CAUSAL_AUDIT", "TRAJECTORY_AUDIT"))
    assert causal["passed"] and trajectory["passed"] and causal["physical_steps"] == 13600
    assert [leg["stop_native"] for leg in trajectory["executed_gears"]] == [2200, 2200]
    base.record.save(output / "RESULT.json", base.record.transport.encoded({
        "passed": True, "original_disposition": "technical_censor", "reconstructed_native": causal["physical_steps"],
        "new_vehicle_steps": 0, "new_physical_replay_steps": 0, "new_native_queries": 0, "new_formal_assignments": 0,
        **metrics,
    }))


if __name__ == "__main__":
    assert sys.argv[1:] == ["saved", "audit"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        output = OUT / "drive"
        output.mkdir()
        try:
            audit(base)
        except Exception as error:
            base.record.save(output / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0,
            }))
            raise
