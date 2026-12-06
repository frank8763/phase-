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
    run.select_method(scope.parents[2].name)
    run.configure()
    module = run.load(run.EXP / "v2421_a_active_view_capture/audit.py")
    module.run = run
    module.main(scope)
    detail = "NATIVE_DECISIONS.jsonl"
    reconstructed = scope / "AUDIT_RECONSTRUCTION" / detail
    if (scope / detail).is_file():
        assert (scope / detail).read_bytes() == reconstructed.read_bytes()
    else:
        assert not reconstructed.exists()
    trial = scope / "vehicle"
    anchor = run.ANCHOR / run.CASE / "REFERENCE/drive/vehicle"
    assert packet(trial) == packet(anchor)
    with np.load(trial / "INITIAL_STATE.npz", allow_pickle=False) as left, np.load(
        anchor / "INITIAL_STATE.npz", allow_pickle=False
    ) as right:
        assert left.files == right.files and all(np.array_equal(left[k], right[k]) for k in left.files)
    comparator = run.ROOT / "runs/v2465_a_delayed_observation_pair" / run.CASE / "NAVIGATE/drive/vehicle"
    ticks = 4000
    with np.load(trial / "NATIVE_TRACE.npz", allow_pickle=False) as left, np.load(
        comparator / "NATIVE_TRACE.npz", allow_pickle=False
    ) as right:
        for key in ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat", "time"):
            assert len(left[key]) >= ticks and np.array_equal(left[key][:ticks], right[key][:ticks]), key
    for field, size in (("SENSORS", ticks//5+1), ("CONTACTS", ticks+1)):
        with gzip.open(trial / f"{field}.json.gz", "rt") as a, gzip.open(
            comparator / f"{field}.json.gz", "rt"
        ) as b:
            assert json.load(a)[:size] == json.load(b)[:size], field
    run.dense.online.branch.write(scope / "PAIR_ENTRY_AUDIT.json", {
        "passed": True, "same_initial_state_and_first_packet": True, "same_measured_prefix_native": ticks,
        "first_packet_sha256": run.dense.entry.fingerprint(packet(trial)),
    })


if __name__ == "__main__":
    main(Path(sys.argv[1]))
