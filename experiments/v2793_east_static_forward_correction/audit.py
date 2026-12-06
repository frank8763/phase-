"""Independently reconstruct the full original prefix and terminal correction."""
import json
from pathlib import Path
import sys

from dispatch import ANCHOR
from run import configure_static, correction


if __name__ == "__main__":
    drive = Path(sys.argv[1])
    static = configure_static()
    capture = static.capture_policy()
    audit = static.frozen_reference("audit.py", "east_terminal_independent_causal")
    runner = audit.runner
    sys.modules["dispatch"] = runner.common.physical
    with (ANCHOR / "NATIVE_REPLIES.jsonl").open() as stream:
        def query(vehicle, packet, route, attempt):
            row = json.loads(stream.readline())
            assert row["native"] == vehicle.count and row["attempt"] == attempt
            assert row["route_index"] == route["cursor"] and row["observation_sha256"] == static.observation_hash(packet)
            return row["response"]

        def reconstruct(vehicle, setup, modules, journal, authority):
            earlier = static.execute(runner, capture, vehicle, setup, modules, journal, "RP-CCR", query, authority)
            assert not stream.readline()
            return correction(runner, vehicle, setup, modules, journal, earlier, authority)

        runner.execute = reconstruct
        audit.main(drive)
