"""Reconstruct the live causal spans and authenticate the shared reset."""
import gzip
import json
from pathlib import Path
import sys

import numpy as np

import run


def packet(root):
    with gzip.open(root / "SENSORS.json.gz", "rt") as stream:
        return json.load(stream)[0]


def main(scope):
    run.select_cell(scope.parents[3].name)
    run.scoped(scope.parents[2].name)
    run.checked(run.OUT / "ADMISSION_READBACK.json")
    original = run.load(run.EXP / "v2421_a_active_view_capture/audit.py")
    original.run = run
    original.main(scope)
    a = scope / "vehicle"
    b = run.WAVE / run.CASE / "REFERENCE/drive/vehicle"
    assert packet(a) == packet(b)
    with np.load(a / "INITIAL_STATE.npz", allow_pickle=False) as x, np.load(
        b / "INITIAL_STATE.npz", allow_pickle=False
    ) as y:
        assert x.files == y.files and all(np.array_equal(x[name], y[name]) for name in x.files)
    run.dense.online.branch.write(scope / "PAIR_ENTRY_AUDIT.json", {
        "passed": True, "same_initial_state_and_first_packet": True,
        "first_packet_sha256": run.dense.entry.fingerprint(packet(a)),
    })


if __name__ == "__main__":
    main(Path(sys.argv[1]))
