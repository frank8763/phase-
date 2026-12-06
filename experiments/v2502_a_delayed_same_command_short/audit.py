"""Verify the measured entry and original retained control spans."""
import gzip
import json
from pathlib import Path
import sys

import numpy as np

import run
from dispatch import WITNESS


def packet(folder):
    with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
        return json.load(stream)[0]


def main(scope):
    run.configure()
    module = run.load(run.EXP / "v2421_a_active_view_capture/audit.py")
    module.run = run
    module.main(scope)
    detail = "FIXED_DECISIONS.jsonl"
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
    evidence = run.ref.read(WITNESS / "drive/RESULT.json")["histories"]["delayed"]
    expected = evidence["first_short_refusal"]
    refusal, = (row for line in (scope / detail).read_text().splitlines()
                if (row := json.loads(line))["type"] == "REFUSE")
    ticks = refusal["native"]
    assert ticks == expected["native"] == 4075
    assert refusal["command"] == expected["command"]
    for key in ("actor_m", "static_m", "rollout_state_sha256", "rollout_ctrl_sha256"):
        assert refusal["certificate"][key] == expected["score"][key], key
    command_a, command_b = (run.ref.read(path / "BODY_COMMANDS.json")[:ticks] for path in (trial, comparator))
    assert len(command_a) == len(command_b) == ticks
    assert all(a[1:] == b[1:] for a, b in zip(command_a, command_b, strict=True))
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
        "same_archived_and_live_short_refusal": True,
    })


if __name__ == "__main__":
    main(Path(sys.argv[1]))
