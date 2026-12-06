"""Render the observed route, signed motion and exact brake boundaries."""
import hashlib
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Circle, Rectangle
import numpy as np

from dispatch import DRIVE, FIGURE, OUT, ROOT


def main():
    assert os.sched_getaffinity(0) == {4}
    readback = json.loads((OUT / "INPUTS.json").read_text())
    for name, expected in readback.items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
    folder = DRIVE / "vehicle"
    setup = json.loads((folder / "SETUP.json").read_text())
    result = json.loads((DRIVE / "RESULT.json").read_text())
    with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        positions = trace["qpos"][:, :2]
        time = trace["time"]
    goal = np.asarray(setup["case"]["goal_xy"])
    distance = np.linalg.norm(positions - goal, axis=1)
    assert math.isclose(float(distance[-1]), result["terminal_distance_m"], abs_tol=1e-12, rel_tol=0.)
    matplotlib.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "phase-v2704", "font.size": 9})
    fig, (layout, progress) = plt.subplots(1, 2, figsize=(8.4, 3.5), layout="constrained")
    obstacles = {"facecolor": "#d8e0e5", "edgecolor": "#9ca9b1", "linewidth": .5, "zorder": 0}
    for x, y, hx, hy in setup["known"]["known_rectangles"]:
        layout.add_patch(Rectangle((x - hx, y - hy), 2 * hx, 2 * hy, **obstacles))
    for x, y, r in setup["known"]["known_circles"]:
        layout.add_patch(Circle((x, y), r, **obstacles))
    colors = {1: "#006f60", -1: "#a14622"}
    labels = {1: "Forward", -1: "Reverse"}
    seen = set()
    start = 0
    for row in result["executed_gears"]:
        gear, moves, stop = row["gear"], row["motion_native"], row["stop_native"]
        assert stop == 2200
        split, end = start + moves, start + moves + stop
        if moves:
            motion = slice(max(0, start - 1), split, 5)
            layout.plot(*positions[motion].T, color=colors[gear], lw=1.7, label=labels[gear] if gear not in seen else None)
            progress.plot(time[motion], distance[motion], color=colors[gear], lw=1.6)
            seen.add(gear)
        tail = np.r_[np.arange(max(0, split - 1), end, 5), end - 1]
        progress.plot(time[tail], distance[tail], color=colors[gear], ls="--", lw=1.1)
        layout.scatter(*positions[end - 1], s=11, color=colors[gear], edgecolors="white", linewidth=.35, zorder=3)
        start = end
    assert start == len(positions) == result["physical_steps"]
    layout.add_patch(Circle(goal, .45, edgecolor="#343d46", facecolor="none", ls=":", lw=1))
    layout.scatter(*goal, marker="+", color="#343d46", s=23)
    layout.scatter(*positions[-1], s=34, marker="o", facecolors="white", edgecolors="#006f60", lw=1, zorder=5)
    layout.set(xlim=(-5, 5), ylim=(-4.5, 1.5), aspect="equal", xlabel="World x (m)", ylabel="World y (m)", title="A   Measured route")
    layout.legend(loc="upper left", frameon=False, ncol=2)
    progress.axhline(.45, color="#343d46", ls=":", lw=1)
    progress.set(xlabel="Simulation time (s)", ylabel="Goal distance (m)", title="B   Mission progress")
    progress.spines[["top", "right"]].set_visible(False)
    progress.grid(axis="y", alpha=.17)
    fig.savefig(FIGURE, metadata={"Date": None})
    fig.savefig(FIGURE.with_suffix(".png"), dpi=240)
    plt.close(fig)


if __name__ == "__main__":
    main()
