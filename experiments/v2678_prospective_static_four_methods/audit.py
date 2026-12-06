"""Independently check the common guard, observed native inputs, and final brake."""
import json
from pathlib import Path
import sys

from static_policy import capture_policy, execute, frozen_reference, observation_hash


if __name__ == "__main__":
    directory, method = sys.argv[1:]
    drive = Path(directory)
    replay_policy = capture_policy()
    audit = frozen_reference("audit.py", "phase_v2678_static_independent_audit")
    runner = audit.runner
    sys.modules["dispatch"] = runner.common.physical
    with (drive / "NATIVE_REPLIES.jsonl").open() as stream:
        def query(vehicle, packet, route, attempt):
            row = json.loads(stream.readline())
            assert row["native"] == vehicle.count and row["attempt"] == attempt
            assert row["route_index"] == route["cursor"] and row["observation_sha256"] == observation_hash(packet)
            return row["response"]

        def reconstruct(vehicle, setup, modules, journal, authority):
            return execute(runner, replay_policy, vehicle, setup, modules, journal, method, query, authority)

        runner.execute = reconstruct
        audit.main(drive)
        assert not stream.readline()
