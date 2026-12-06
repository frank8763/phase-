"""Render goal-distance traces from the recorded paired trajectories."""
import gzip
import hashlib
import json
import math
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["svg.hashsalt"] = "phase-v2594-reserved-vertical-commitment"
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
OUT = RUNS / Path(__file__).resolve().parent.name
LONG_COLOR = "#126656"
SHORT_COLOR = "#963b2b"
PAIR_SPECS = (
    {
        "phase": "east", "name": "East phase · reserved route", "root": 11715,
        "long": "v2593_vertical_reserved_east_commitment_pair/long/drive",
        "short": "v2593_vertical_reserved_east_commitment_pair/short/drive",
        "final_long": "v2593_vertical_reserved_east_commitment_pair/long/drive/RESULT.json",
        "long_status": "Strict arrival", "long_class": "strict_arrival",
        "tags": ("phase-v2593-vertical-reserved-east-commitment-pair-long-physical",
                  "phase-v2593-vertical-reserved-east-commitment-pair-short-physical"),
    },
    {
        "phase": "west", "name": "West phase · reserved route", "root": 6915,
        "long": "v2585_vertical_reserved_west_actual_terminal_extension/long/drive",
        "short": "v2586_vertical_reserved_west_terminal_matched_short/short/drive",
        "final_long": "v2585_vertical_reserved_west_actual_terminal_extension/long/drive/RESULT.json",
        "long_status": "Strict arrival", "long_class": "strict_arrival",
        "tags": ("phase-v2585-vertical-reserved-west-actual-terminal-extension-long-physical",
                  "phase-v2586-vertical-reserved-west-terminal-matched-short-short-physical"),
    },
)


def read(path):
    return json.loads(path.read_text())


def remote(tag):
    path = RUNS / (tag + "-20261206-transport/REMOTE_CLOSURE.json")
    proof = read(path)
    assert proof["verified_blocks"] >= 1 and proof["verified_members"] >= 1
    return {key: proof[key] for key in ("release", "release_id", "archive_sha256")}


def arrays(pair, goal):
    head = pair["root"]
    long_drive, short_drive = (RUNS / pair[key] for key in ("long", "short"))
    short = read(short_drive / "RESULT.json")
    assert short["matched_late_prefix_native"] == head
    common = head + short["additional_moving_native"]
    folders = [d / "vehicle" for d in (long_drive, short_drive)]
    with np.load(folders[0] / "NATIVE_TRACE.npz", allow_pickle=False) as a, np.load(
        folders[1] / "NATIVE_TRACE.npz", allow_pickle=False,
    ) as b:
        assert set(a.files) == set(b.files)
        assert all(np.array_equal(a[key][:common], b[key][:common]) for key in a.files)
        times = [data["time"][head - 1:] - data["time"][head - 1] for data in (a, b)]
        distances = [np.linalg.norm(data["qpos"][head - 1:, :2] - goal, axis=1) for data in (a, b)]
    for name, limit in (("SENSORS.json.gz", common // 5 + 1), ("CONTACTS.json.gz", common + 1)):
        with gzip.open(folders[0] / name, "rt") as a, gzip.open(folders[1] / name, "rt") as b:
            assert json.load(a)[:limit] == json.load(b)[:limit]
    a, b = (read(folder / "BODY_COMMANDS.json") for folder in folders)
    assert [row[1:] for row in a[:common]] == [row[1:] for row in b[:common]]
    long = read(RUNS / pair["final_long"])
    assert long["classification"] == "strict_arrival" and long["terminal_extension_stop_native"] == 2200
    assert long["matched_late_prefix_native"] == head
    assert short["classification"] == "safety_refusal" and short["stop_native"] == 2200
    assert all(math.isclose(float(line[-1]), metric["terminal_distance_m"], abs_tol=1e-10, rel_tol=0.)
               for line, metric in zip(distances, (long, short), strict=True))
    assert all(read(directory / "REPLAY.json")["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
               for directory in (long_drive, short_drive))
    return times, distances, {
        "phase": pair["phase"], "root_native": head, "matched_prefix_native": common,
        "long": {"classification": pair["long_class"], "terminal_distance_m": long["terminal_distance_m"],
                 "physical_steps": len(a)},
        "short": {"classification": short["classification"], "terminal_distance_m": short["terminal_distance_m"],
                  "physical_steps": len(b)},
        "source_releases": [remote(tag) for tag in pair["tags"]],
    }


def main():
    assert os.sched_getaffinity(0) == {4}
    figure, axes = plt.subplots(1, 2, figsize=(7.5, 3.05), sharex=True, sharey=True, layout="constrained")
    results = []
    for ax, pair in zip(axes, PAIR_SPECS, strict=True):
        task = RUNS / "v2549_vertical_full_stop_reference" / ("horizontal_" + pair["phase"] + "_limit") / "TASK.json"
        periods, distances, result = arrays(pair, np.asarray(read(task)["goal_xy"]))
        results.append(result)
        ax.axhline(.45, color="#515861", lw=1, ls=(0, (2, 2)), label="Goal-radius cutoff", zorder=1)
        ax.plot(periods[0], distances[0], color=LONG_COLOR, lw=1.75, label="Long commitments", zorder=2)
        ax.plot(periods[1], distances[1], color=SHORT_COLOR, lw=1.65, ls=(0, (5, 2)), label="Five-step commitments", zorder=3)
        ax.scatter([periods[0][-1], periods[1][-1]], [distances[0][-1], distances[1][-1]],
                   c=[LONG_COLOR, SHORT_COLOR], s=24, zorder=4)
        ax.set_title(pair["name"], loc="left", fontsize=10, fontweight="semibold")
        ax.text(.98, .94, pair["long_status"], transform=ax.transAxes, fontsize=8, color=LONG_COLOR,
                ha="right", va="top")
        ax.set_xlim(-1, 126)
        ax.set_ylim(0, 6.45)
        ax.set_xticks(np.arange(0, 121, 30))
        ax.tick_params(labelsize=8)
        ax.grid(axis="y", color="#e4e7e9", lw=.7)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Distance to goal (m)", fontsize=9)
    figure.supxlabel("Simulated time after the shared departure state (s)", fontsize=9)
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles[1:] + handles[:1], labels[1:] + labels[:1], loc="outside upper center", ncol=3,
                  frameon=False, fontsize=8)
    out = OUT / "drive"
    out.mkdir(parents=True, exist_ok=True)
    figure.savefig(out / "RESERVED_VERTICAL_MATCHED_COMMITMENT.svg", metadata={"Date": None})
    figure.savefig(out / "RESERVED_VERTICAL_MATCHED_COMMITMENT.png", dpi=240)
    output = {"passed": True, "pairs": results, "new_physical_steps": 0, "new_formal_outcomes": 0,
              "figures": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in out.glob("RESERVED_VERTICAL_MATCHED_COMMITMENT.*")}}
    (out / "RESULT.json").write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
