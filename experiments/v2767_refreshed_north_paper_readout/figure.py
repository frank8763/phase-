"""Plot the verified physical continuations after the chosen common root."""
import hashlib
import json
import os

os.environ.setdefault("MPLBACKEND", "Agg")
import matplotlib.pyplot as plt
import numpy as np

from dispatch import ARMS, OUT, ROOT, TERMINAL


COLORS = ("#00747A", "#74459A", "#AE5217", "#536734", "#47576E")
MARKERS = {"strict_arrival": "o", "safety_refusal": "s", "other_nonarrival": "D"}


def draw(data, destination):
    plt.rcParams.update({"font.size": 9, "svg.fonttype": "none", "axes.spines.top": False, "axes.spines.right": False})
    fig, (distance_axis, safety_axis) = plt.subplots(2, 1, sharex=True, figsize=(7.3, 5), layout="constrained")
    root = data["root"]
    for label, color in zip(ARMS, COLORS):
        row = data["arms"][label]
        if row["classification"] not in TERMINAL:
            continue
        path = ROOT / data["traces"][label]
        with np.load(path, allow_pickle=False) as trace:
            xy, clearance, native_time = (trace[key][root - 1:] for key in ("qpos", "clearance", "time"))
        xy = xy[:, :2]
        elapsed = native_time - native_time[0]
        distance = np.linalg.norm(xy - np.asarray(data["goal"]), axis=1)
        assert len(elapsed) == row["physical_steps"] - root + 1
        assert abs(distance[-1] - row["terminal_distance_m"]) < 1e-10
        stop = len(elapsed) - row["stop_native"] - 1
        for axis, values in ((distance_axis, distance), (safety_axis, clearance)):
            axis.plot(elapsed[:stop + 1], values[:stop + 1], color=color, lw=1.35, label=row["method"])
            axis.plot(elapsed[stop:], values[stop:], color=color, lw=1.2, ls="--")
            axis.scatter(elapsed[-1], values[-1], s=24, marker=MARKERS[row["classification"]], color=color, zorder=4)
    distance_axis.axhline(data["goal_radius"], color="#555", lw=0.8, ls=":", label="Position limit")
    safety_axis.axhline(0.15, color="#555", lw=0.8, ls=":", label="Physical clearance floor")
    distance_axis.set_ylabel("Goal distance (m)")
    safety_axis.set_ylabel("Measured clearance (m)")
    safety_axis.set_xlabel("Simulated time after the common root (s)")
    safety_axis.set_ylim(bottom=0)
    distance_axis.legend(frameon=False, ncols=3, loc="upper right", fontsize=8)
    safety_axis.legend(handles=[safety_axis.lines[-1]], frameon=False, loc="upper right", fontsize=8)
    for axis in (distance_axis, safety_axis):
        axis.grid(axis="y", alpha=0.2)
    fig.savefig(destination, format="svg", metadata={"Date": None})
    plt.close(fig)


def main():
    assert os.sched_getaffinity(0) == {4}
    data = json.loads((OUT / "INPUTS.json").read_bytes())
    for name, expected in data["hashes"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
    output = OUT / "drive"
    output.mkdir()
    draw(data, output / "REFRESHED_ROOT.svg")


if __name__ == "__main__":
    main()
