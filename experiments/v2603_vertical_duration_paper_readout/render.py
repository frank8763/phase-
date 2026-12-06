"""Compare archived physical prefixes and plot the duration intervention."""
import gzip
import hashlib
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams.update({"svg.hashsalt": "phase-v2603", "font.size": 8})
from matplotlib import pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
OUT = RUNS / Path(__file__).resolve().parent.name
SHORT = RUNS / "v2602_vertical_native_2600_pair"
LONG = RUNS / "v2599_vertical_native_matched_commitment"
ASSIGNED = ("west-rpp", "west-dwa")
START, SWITCH = 6915, 9515


def read(path):
    return json.loads(path.read_bytes())


def compressed(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def pair(arm, goal):
    drives = [root / arm / "drive" for root in (SHORT, LONG)]
    folders = [drive / "vehicle" for drive in drives]
    with np.load(folders[0] / "NATIVE_TRACE.npz", allow_pickle=False) as short, np.load(
        folders[1] / "NATIVE_TRACE.npz", allow_pickle=False,
    ) as long:
        assert short.files == long.files
        assert all(np.array_equal(short[key][:SWITCH], long[key][:SWITCH]) for key in short.files)
        times = [rows["time"][START - 1:] - rows["time"][START - 1] for rows in (short, long)]
        distance = [np.linalg.norm(rows["qpos"][START - 1:, :2] - goal, axis=1) for rows in (short, long)]
    for filename, length in (("CONTACTS.json.gz", SWITCH + 1), ("SENSORS.json.gz", SWITCH // 5 + 1)):
        short, long = (compressed(folder / filename) for folder in folders)
        assert short[:length] == long[:length]
    short, long = (read(folder / "BODY_COMMANDS.json") for folder in folders)
    assert [row[1:] for row in short[:SWITCH]] == [row[1:] for row in long[:SWITCH]]
    assert short[SWITCH][1:3] == [0., 0.] and long[SWITCH][1:3] != [0., 0.]
    result = read(drives[0] / "RESULT.json")
    assert result["passed"] and result["matched_late_prefix_native"] == START
    assert result["advance_native"] == 2600 and result["stop_native"] == 2200
    assert result["physical_steps"] == len(short) and result["classification"] == "other_nonarrival"
    assert abs(float(distance[0][-1]) - result["terminal_distance_m"]) <= 1e-10
    audit = read(drives[0] / "CAUSAL_AUDIT.json")
    assert audit["passed"] and audit["maximum_actor_coverage_gap_m"] == 0.
    long_status = "technical_censor" if arm == "west-rpp" else "other_nonarrival"
    return times, distance, {
        "arm": arm, "departure_native": START, "exact_common_native_steps": SWITCH,
        "short": result, "short_minimum_physical_reserve_m": audit["minimum_physical_reserve_m"],
        "long_original_classification": long_status,
    }


def main():
    assert os.sched_getaffinity(0) == {4}
    assert (SHORT / "QUEUE_EXIT").read_text().strip() == "0"
    registered = read(SHORT / "SUMMARY/drive/RESULT.json")
    assert registered["new_formal_assignments"] == 0 and registered["preflight_admitted"]
    original = read(LONG / "SUMMARY/drive/RESULT.json")
    witness = read(RUNS / "v2601_vertical_native_reserve_diagnosis/drive/RESULT.json")
    task = read(RUNS / "v2580_vertical_reserved_route_dynamic_transfer/horizontal_west_limit/TASK.json")
    goal = np.asarray(task["goal_xy"])
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.1), sharex=True, sharey=True, layout="constrained")
    rows = {}
    for arm, ax in zip(ASSIGNED, axes, strict=True):
        duration, distance, result = pair(arm, goal)
        assert original["arms"][arm]["classification"] == result["long_original_classification"]
        assert registered["arms"][arm]["classification"] == result["short"]["classification"]
        rows[arm] = result
        method = registered["arms"][arm]["method"]
        ax.set_title(method, loc="left", fontweight="semibold")
        ax.plot(duration[1], distance[1], lw=1.45, color="#a14c28", ls="--",
                label="3,400 steps, censored" if method == "RPP" else "3,400 steps")
        ax.plot(duration[0], distance[0], lw=1.65, color="#186658", label="2,600 steps")
        ax.axvline(26, lw=.85, color="#60656c", ls=":", label="Earlier brake begins")
        if method == "RPP":
            first = (witness["arms"][arm]["first_negative_native"] - START) * .01
            ax.axvline(first, lw=.95, color="#a14c28", ls=":", label="Long RPP reserve turns negative")
        ax.set(xlim=(0, 57), ylim=(2.25, 6.55))
        ax.grid(axis="y", color="#e2e5e8", lw=.7)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(loc="lower left", frameon=False, fontsize=7)
    axes[0].set_ylabel("Measured distance to goal (m)")
    fig.supxlabel("Simulated time after the common departure (s)")
    drive = OUT / "drive"
    drive.mkdir()
    paths = [drive / ("WEST_COMMITMENT_DURATION." + suffix) for suffix in ("svg", "png")]
    fig.savefig(paths[0], metadata={"Date": None})
    fig.savefig(paths[1], dpi=220)
    report = {"passed": True, "new_formal_assignments": 0, "new_physical_steps": 0, "arms": rows,
              "figures": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}}
    (drive / "RESULT.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
