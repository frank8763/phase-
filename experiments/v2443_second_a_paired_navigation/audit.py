"""Reconstruct the causal scopes and verify the exact pre-decision histories."""
import gzip
import json
from pathlib import Path
import sys

import numpy as np

import run


def compare(scope, old):
    new, previous = scope / "vehicle", old / "vehicle"
    for evidence in ("INITIAL_STATE", "NATIVE_TRACE"):
        with np.load(new / f"{evidence}.npz", allow_pickle=False) as current, np.load(
            previous / f"{evidence}.npz", allow_pickle=False
        ) as original:
            assert current.files == original.files
            for field in current.files:
                left, right = current[field], original[field]
                if evidence == "NATIVE_TRACE":
                    assert len(left) >= run.CHECK and len(right) >= run.CHECK
                    left, right = left[:run.CHECK], right[:run.CHECK]
                assert np.array_equal(left, right), field
    assert run.ref.read(new / "BODY_COMMANDS.json")[:run.CHECK] == run.ref.read(previous / "BODY_COMMANDS.json")[:run.CHECK]
    for field, size in (("SENSORS", run.CHECK//5+1), ("CONTACTS", run.CHECK+1)):
        with gzip.open(new / f"{field}.json.gz", "rt") as saved, gzip.open(
            previous / f"{field}.json.gz", "rt"
        ) as reference:
            assert json.load(saved)[:size] == json.load(reference)[:size], field
    run.dense.online.branch.write(scope / "PREFIX_AUDIT.json",
        {"same_measured_prefix_native": run.CHECK, "full_state_controls_contacts_and_sensors_equal": True})


if __name__ == "__main__":
    scope = Path(sys.argv[1])
    arm = scope.parents[2].name
    run.scoped(arm)
    auditor = run.load(run.EXP / "v2421_a_active_view_capture/audit.py")
    auditor.run = run
    auditor.main(scope)
    compare(scope, run.own_reference(arm))
