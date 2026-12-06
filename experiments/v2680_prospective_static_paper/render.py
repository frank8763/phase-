"""Verify the paired physical tapes and render the static paper result."""
import gzip
import hashlib
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np

from dispatch import METHODS, OUT, ROOT


def first_scan(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)[0]


def main():
    assert os.sched_getaffinity(0) == {4}
    inputs = json.loads((OUT / "INPUTS.json").read_text())
    for name, sha in inputs["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name

    matplotlib.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "phase-v2680", "font.size": 9})
    fig, (progress, endpoint) = plt.subplots(1, 2, figsize=(8.5, 3.4), layout="constrained",
                                            gridspec_kw={"width_ratios": [1.4, 1]})
    palette = ("#00725f", "#ae552c", "#315b85", "#765297")
    anchor = ROOT / inputs["reference"]
    setup = json.loads((anchor / "SETUP.json").read_text())
    first = first_scan(anchor / "SENSORS.json.gz")
    with np.load(anchor / "INITIAL_STATE.npz", allow_pickle=False) as source:
        initial = source["state"]
    goal = np.asarray(setup["case"]["goal_xy"])
    assert setup["actor"] is None
    for method, color in zip(METHODS, palette, strict=True):
        row = inputs["arms"][method]
        folder = ROOT / row["tape"]
        assert json.loads((folder / "SETUP.json").read_text()) == setup
        assert first_scan(folder / "SENSORS.json.gz") == first
        assert inputs["files"][str((folder / "scene_model.mjb").relative_to(ROOT))] == setup["model_sha256"]
        with np.load(folder / "INITIAL_STATE.npz", allow_pickle=False) as recorded:
            assert np.array_equal(recorded["state"], initial)
        with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
            time = trace["time"]
            distance = np.linalg.norm(trace["qpos"][:, :2] - goal, axis=1)
        motion = row["motion_native"]
        assert len(time) == row["physical_steps"] == motion + 2200
        assert math.isclose(float(distance[-1]), row["terminal_distance_m"], rel_tol=0., abs_tol=1e-12)
        line, = progress.plot(time[:motion:5], distance[:motion:5], color=color, label=method, lw=1.75)
        tail = np.r_[np.arange(motion - 1, len(time), 5), len(time) - 1]
        progress.plot(time[tail], distance[tail], color=line.get_color(), linestyle="--", lw=1.25)
        marker = "o" if row["classification"] == "strict_arrival" else "s"
        progress.scatter(time[-1], distance[-1], color=color, marker=marker, s=28, zorder=5)
        endpoint.scatter(distance[-1], row["terminal_heading_rad"], color=color, marker=marker, s=35, zorder=5)

    progress.axhline(.45, color="#353d43", linestyle=":", lw=1)
    progress.set(xlabel="Simulation time (s)", ylabel="Goal distance (m)", title="A   Measured trajectories")
    progress.legend(loc="upper right", frameon=False, ncol=2, fontsize=8)
    endpoint.axvline(.45, color="#353d43", linestyle=":", lw=1)
    endpoint.axhline(.15, color="#353d43", linestyle=":", lw=1)
    endpoint.fill_between([0, .45], 0, .15, color=palette[0], alpha=.12)
    endpoint.set(xlabel="Stopped goal distance (m)", ylabel="Stopped heading error (rad)",
                 title="B   Stopped pose", xlim=(0, None), ylim=(0, None))
    for ax in (progress, endpoint):
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=.15)
        ax.set_axisbelow(True)
    drive = OUT / "drive"
    fig.savefig(drive / "PROSPECTIVE_STATIC_COMPARISON.svg", metadata={"Date": None})
    fig.savefig(drive / "PROSPECTIVE_STATIC_COMPARISON.png", dpi=240)
    plt.close(fig)
    (drive / "RESULT.json").write_text(json.dumps({"passed": True, "paired_reset_and_first_lidar": True,
        "new_physical_steps": 0, "new_solver_calls": 0, "new_formal_assignments": 0}, indent=2) + "\n")


if __name__ == "__main__":
    main()
