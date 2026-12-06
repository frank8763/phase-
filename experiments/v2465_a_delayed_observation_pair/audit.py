"""Verify the measured entry and original retained control spans."""
import gzip
import json
from pathlib import Path
import sys

import numpy as np

import run


def packet(folder):
    with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
        return json.load(stream)[0]


def main(scope):
    run.configure()
    module = run.load(run.EXP / "v2421_a_active_view_capture/audit.py")
    module.run = run
    module.main(scope)
    trial = scope / "vehicle"
    anchor = run.ANCHOR / run.CASE / "REFERENCE/drive/vehicle"
    assert packet(trial) == packet(anchor)
    with np.load(trial / "INITIAL_STATE.npz", allow_pickle=False) as left, np.load(
        anchor / "INITIAL_STATE.npz", allow_pickle=False
    ) as right:
        assert left.files == right.files and all(np.array_equal(left[k], right[k]) for k in left.files)
    run.dense.online.branch.write(scope / "PAIR_ENTRY_AUDIT.json", {
        "passed": True, "same_initial_state_and_first_packet": True,
        "first_packet_sha256": run.dense.entry.fingerprint(packet(trial)),
    })


if __name__ == "__main__":
    main(Path(sys.argv[1]))
