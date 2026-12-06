"""Plot measured goal distance after the matched dynamic stop."""
import gzip
import hashlib
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

from dispatch import LABELS, METHODS, OUT, ROOT


def scans(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def main():
    assert os.sched_getaffinity(0) == {4}
    inputs = json.loads((OUT / "PLOT_INPUTS.json").read_text())
    for name, sha in inputs["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
    matplotlib.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "phase-v2676", "font.size": 8.5})
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.6), sharex=True, sharey=True)
    palette = dict(zip(METHODS, ("#00725f", "#ae552c", "#315b85", "#765297"), strict=True))
    result = {}
    for phase, ax in zip(("east", "west"), axes, strict=True):
        anchor = ROOT / inputs["anchors"][phase]["vehicle"]
        prefix = inputs["anchors"][phase]["native"]
        old_scans = scans(anchor / "SENSORS.json.gz")
        old_contacts = scans(anchor / "CONTACTS.json.gz")
        assert len(old_contacts) == prefix + 1
        rows = {method: inputs["arms"][f"{phase}-{method.lower()}"] for method in METHODS}
        for method, row in rows.items():
            if "vehicle" not in row:
                continue
            folder = ROOT / row["vehicle"]
            setup = json.loads((folder / "SETUP.json").read_text())
            assert (folder / "SETUP.json").read_bytes() == (anchor / "SETUP.json").read_bytes()
            tape_scans = scans(folder / "SENSORS.json.gz")
            assert all(a == b for a, b in zip(old_scans, tape_scans[:len(old_scans)], strict=True))
            assert scans(folder / "CONTACTS.json.gz")[:prefix + 1] == old_contacts
            goal = np.asarray(setup["case"]["goal_xy"])
            with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
                    anchor / "NATIVE_TRACE.npz", allow_pickle=False) as old:
                assert prefix == len(old["time"]) == row["matched_prefix_native"]
                assert all(np.array_equal(old[name], trace[name][:prefix]) for name in
                           ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat", "time"))
                distance = np.linalg.norm(trace["qpos"][prefix - 1:, :2] - goal, axis=1)
                time = trace["time"][prefix - 1:] - trace["time"][prefix - 1]
            assert len(distance) == row["physical_steps"] - prefix + 1
            assert math.isclose(float(distance[-1]), row["terminal_distance_m"], rel_tol=0., abs_tol=1e-12)
            line = palette[method]
            brake = len(distance) - 2201
            assert brake == row["motion_native"] and brake >= 0
            ax.plot(time[:brake + 1:5], distance[:brake + 1:5], color=line, linewidth=1.7)
            ax.plot(time[brake::5], distance[brake::5], color=line, linewidth=1.3, linestyle="--")
            ax.plot(time[-1], distance[-1], marker="o" if row["classification"] == "strict_arrival" else "s",
                    color=line, ms=4.5, markeredgecolor="white", markeredgewidth=.45)
            row["starting_distance_m"] = float(distance[0])
        ax.set(title=f"{phase.title()} actor phase", xlabel="Time since measured stop (s)")
        ax.axhline(.45, color="#353d43", linestyle=":", linewidth=1)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=.15)
        ax.set_axisbelow(True)
        result[phase] = rows
    axes[0].set_ylabel("Measured distance to goal (m)")
    fig.legend([Line2D([], [], color=palette[name], lw=1.8) for name in METHODS], METHODS,
               frameon=False, ncol=4, loc="lower center", bbox_to_anchor=(.5, .01))
    fig.tight_layout(rect=(0., .12, 1., 1.))
    drive = OUT / "drive"
    fig.savefig(drive / "VERTICAL_EQUAL_LONG_COMPARISON.svg", metadata={"Date": None})
    fig.savefig(drive / "VERTICAL_EQUAL_LONG_COMPARISON.png", dpi=240)
    plt.close(fig)
    counts = {label: sum(row["classification"] == label for rows in result.values() for row in rows.values())
              for label in LABELS}
    with (drive / "RESULT.json").open("x") as stream:
        json.dump({"completed": True, "phases": result, "counts": counts, "new_physical_steps": 0,
                   "new_solver_calls": 0, "new_formal_assignments": 0}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
