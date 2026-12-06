"""Verify the paired admission decision and draw its measured contrast."""
import gzip
import hashlib
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2718_north_admission_paper"
TICK = 4600


def json_lines(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def decision(drive):
    rows = [row for row in json_lines(drive / "DECISIONS.jsonl") if row.get("native") == TICK]
    candidate, = [row for row in rows if row["kind"] == "candidate" and row["motion_native"] == 80]
    chosen, = [row for row in rows if row["kind"] == "motion"]
    reply, = [row for row in json_lines(drive / "NATIVE_REPLIES.jsonl") if row["native"] == TICK]
    profile = {key: value for key, value in reply["response"]["profile"].items() if key != "elapsed_s"}
    return candidate, chosen, reply["observation_sha256"], profile


def main():
    assert os.sched_getaffinity(0) == {4}
    binding = json.loads((OUT / "INPUTS.json").read_bytes())
    for path, digest in binding["sha256"].items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, path
    arms = [ROOT / path for path in binding["drives"]]
    vehicle = [path / "vehicle" for path in arms]
    with np.load(vehicle[0] / "NATIVE_TRACE.npz", allow_pickle=False) as a, np.load(
        vehicle[1] / "NATIVE_TRACE.npz", allow_pickle=False,
    ) as b:
        assert set(a.files) == set(b.files)
        for key in a.files:
            assert np.array_equal(a[key][:TICK], b[key][:TICK]), key
        first_difference = int(np.flatnonzero(np.any(a["ctrl"][:len(b["ctrl"])] != b["ctrl"], axis=1))[0] + 1)
    for name, end in (("CONTACTS.json.gz", TICK + 1), ("SENSORS.json.gz", TICK // 5 + 1)):
        left, right = [json.loads(gzip.decompress((path / name).read_bytes())) for path in vehicle]
        assert left[:end] == right[:end]
    full, axis = map(decision, arms)
    assert full[2:] == axis[2:]
    assert full[0]["requests_sha256"] == axis[0]["requests_sha256"]
    assert full[0]["proof"]["admitted"] and not axis[0]["proof"]["admitted"]
    assert [full[1]["motion_native"], axis[1]["motion_native"]] == [80, 5]
    values = [case[0]["proof"]["actor_lower_m"] for case in (full, axis)]
    threshold = .24353421020226934
    assert values[0] >= threshold > values[1]
    result = {
        "matched_native_tick": TICK, "first_control_difference_native": first_difference,
        "same_observation_and_native_profile": True, "candidate_motion_native": 80,
        "brake_native": 2200, "prediction_threshold_m": threshold, "actor_clearance_lower_m": values,
        "selected_motion_native": [full[1]["motion_native"], axis[1]["motion_native"]],
        "new_physical_steps": 0,
    }
    drive = OUT / "drive"
    drive.mkdir()
    (drive / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")

    fig, axes = plt.subplots(1, 2, figsize=(7.4, 2.6), layout="constrained")
    labels = ("Periodic history", "Axis cells")
    colors = ("#14686F", "#89623F")
    axes[0].barh(labels, values, color=colors, height=.52)
    axes[0].axvline(threshold, color="#263238", linestyle="--", linewidth=1, label="Prediction cutoff")
    axes[0].legend(loc="upper left", frameon=False, fontsize=8)
    axes[0].set_xlabel("Actor clearance lower bound (m)")
    axes[0].set_title("Same 80-step proposal + full brake", loc="left", fontsize=10)
    axes[0].set_xlim(0, .32)
    axes[1].barh(labels, result["selected_motion_native"], color=colors, height=.52)
    axes[1].set_xlabel("Admitted motion (native steps)")
    axes[1].set_title("Selected motion at matched state", loc="left", fontsize=10)
    axes[1].set_xlim(0, 90)
    for ax in axes:
        ax.invert_yaxis()
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
    fig.savefig(drive / "NORTH_EAST_ADMISSION.svg", metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    main()
