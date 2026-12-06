"""Reconstruct native selection and every executed span from the measured tape."""
import json
from pathlib import Path
import sys

from dispatch import EXP, TRANSFER
from run import execute, identity, scoped


def main(drive, phase, method):
    audit = scoped(EXP / TRANSFER.name, "engine.py").audit_engine(phase)
    runner = audit.runner
    sys.modules["dispatch"] = runner.common.physical
    with (drive / "NATIVE_REPLIES.jsonl").open() as stream:
        def query(vehicle, packet, route, attempt):
            row = json.loads(stream.readline())
            assert row["native"] == vehicle.count and row["attempt"] == attempt
            assert row["route_index"] == route["cursor"] and row["observation_sha256"] == identity(packet)
            return row["response"]

        def reconstruct(vehicle, setup, modules, journal, authority):
            return execute(vehicle, setup, modules, journal, phase, method, runner.worker, query, authority)

        runner.execute = reconstruct
        audit.main(drive)
        assert not stream.readline()


if __name__ == "__main__":
    drive, phase, method = sys.argv[1:]
    main(Path(drive), phase, method)
