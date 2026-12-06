"""Audit the live run and extend exact pairing through the matched command prefix."""
import gzip
import json
from pathlib import Path
import sys

import numpy as np

import run
from dispatch import DENSE, WITNESS, load


def audit(scope):
    comparator = load(run.EXP / "v2485_b_opposite_native_feedback/audit.py")
    evidence = comparator.audit(scope, scope)
    read = run.ref.read
    expected = read(WITNESS / "drive/RESULT.json")["first_short_refusal"]
    commands = comparator.rows(scope / "NATIVE_DECISIONS.jsonl")
    refused, = (row for row in commands if row["type"] == "REFUSE")
    assert refused["native"] == expected["native"]
    assert refused["command"] == expected["command"]
    for key in ("actor_m", "static_m", "rollout_state_sha256", "rollout_ctrl_sha256"):
        assert refused["certificate"][key] == expected["score"][key], key

    prefix = refused["native"]
    left, right = scope / "vehicle", DENSE / "vehicle"
    with np.load(left / "NATIVE_TRACE.npz", allow_pickle=False) as current, np.load(
        right / "NATIVE_TRACE.npz", allow_pickle=False
    ) as reference:
        assert current.files == reference.files
        assert all(np.array_equal(current[key][:prefix], reference[key][:prefix]) for key in current.files)
    recorded = read(left / "BODY_COMMANDS.json")[:prefix]
    archived = read(right / "BODY_COMMANDS.json")[:prefix]
    assert len(recorded) == len(archived) == prefix
    assert all(a[1:] == b[1:] for a, b in zip(recorded, archived, strict=True))
    for name, size in (("CONTACTS", prefix + 1), ("SENSORS", prefix // 5 + 1)):
        with gzip.open(left / f"{name}.json.gz", "rt") as current, gzip.open(
            right / f"{name}.json.gz", "rt"
        ) as reference:
            assert json.load(current)[:size] == json.load(reference)[:size], name
    evidence["same_measured_command_prefix_native"] = prefix
    evidence["same_archived_and_live_short_refusal"] = True
    return evidence


if __name__ == "__main__":
    scope = Path(sys.argv[1])
    result = audit(scope)
    run.online.branch.write(scope / "TRAJECTORY_AUDIT.json", result)
    assert result["passed"]
