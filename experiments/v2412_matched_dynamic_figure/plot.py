"""Plot the four auditable dynamic B crossing pairs."""
from pathlib import Path
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
OLD = RUNS / "v2390_dense_causal_prospective"
NEW = RUNS / "v2409_joint_and_reference_readout"
OUT = RUNS / "v2412_matched_dynamic_figure"

LABELS = (
    "−0.30 m\nposition only",
    "+0.30 m\nposition only",
    "−0.30 m / +4 s\njoint shift",
    "+0.30 m / −4 s\njoint shift",
)


def read(path):
    return json.loads(path.read_text())


def main():
    assert os.sched_getaffinity(0) == {5}
    refresh = sys.argv[1:] == ["--refresh-render"]
    assert not sys.argv[1:] or refresh
    cases = ("minus30", "plus30")
    data = []
    for case in cases:
        pair = read(OLD / case / "PAIR/drive/RESULT.json")
        arm = pair["arms"]
        assert pair["passed"] and not arm["original_long"]["development_pose_arrival"]
        assert arm["dense_goal_aware"]["development_pose_arrival"]
        data.append({"baseline_m": arm["original_long"]["goal_distance_m"],
                     "dense_m": arm["dense_goal_aware"]["goal_distance_m"],
                     "prefix_native": pair["shared_prefix"]["same_measured_prefix_native"]})
    latest = read(NEW / "drive/RESULT.json")["joint_crossing_cases"]
    for case in cases:
        pair = latest[case]
        old, new = (pair["arms"][role] for role in ("LONG", "DENSE"))
        assert old["status"] == "safety_refusal" and new["status"] == "arrival"
        data.append({"baseline_m": old["goal_distance_m"], "dense_m": new["goal_distance_m"],
                     "prefix_native": pair["same_measured_prefix_native"]})

    plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False,
                         "savefig.facecolor": "white", "axes.axisbelow": True})
    fig, ax = plt.subplots(figsize=(8.6, 4.0), layout="constrained")
    y = list(range(4))[::-1]
    before = [row["baseline_m"] for row in data]
    after = [row["dense_m"] for row in data]
    ax.hlines(y, after, before, linewidth=2, color="#A1AAB2")
    ax.scatter(before, y, marker="x", linewidth=2, s=100, zorder=3, color="#A1432C", label="Broad forecast, fixed duration")
    ax.scatter(after, y, marker="o", s=72, zorder=3, color="#176B68", label="Dense causal history, goal-aware duration")
    ax.axvline(.45, color="#4D596A", linestyle="--", linewidth=1.2, label="Arrival range limit")
    for rank, x1, x2 in zip(y, before, after, strict=True):
        ax.text(x1+.065, rank, f"{x1:.3f}", ha="left", va="center", fontsize=10, color="#78311F")
        ax.text(x2+.035, rank+.22, f"{x2:.3f}", ha="center", va="center", fontsize=10, color="#125954")
    ax.set(xlim=(0., 2.7), ylim=(-.45, 3.63), yticks=y, yticklabels=LABELS,
           xlabel="Terminal distance to goal (m)")
    ax.grid(axis="x", color="#E4E8EB")
    ax.legend(loc="lower center", bbox_to_anchor=(.5, 1.00), fontsize=9, ncols=3, frameon=False)
    path = ROOT / "docs/figures/phase_paired_dynamic_transfer_20261206.png"
    assert path.exists() == refresh
    fig.savefig(path, dpi=240)
    if refresh:
        return
    description = ROOT / "docs/PHASE_PAIRED_DYNAMIC_TRANSFER_FIGURE_20261206.md"
    with description.open("x") as stream:
        stream.write("# Matched dynamic B transfer\n\n"
            "![Terminal distances for four measured B crossing pairs](figures/phase_paired_dynamic_transfer_20261206.png)\n\n"
            "Each row is a fixed pair with common full initial state and noise seed. The benchmark defines "
            "arrival by terminal range, yaw and measured speed. Every dense goal-aware arm reached that "
            "full condition, and every original broad fixed-duration arm safely stopped outside it. "
            "All eight trajectories include complete 2,200-step stopping, exact replay and independent safety "
            "and causal audits. The first two rows vary position and the last two vary position and phase with "
            "a fresh measurement seed. These are development cases under the declared periodic B actor class.\n\n"
            "The shared exact prefixes in top-to-bottom order were 3,475, 3,465, 3,045 and 3,875 physical steps. "
            "The three-arm comparison at the original negative shift further isolates duration from forecast "
            "sampling. Formal experiment counts and overall algorithm superiority remain open.\n\n"
            "[Joint transfer evidence](PHASE_JOINT_CROSSING_AND_REFERENCE_DIAGNOSIS_20261206.md) · "
            "[Matched duration ablation](PHASE_STATIC_SUPERVISOR_AND_DYNAMIC_ABLATION_VERIFIED_20261206.md)\n")
    (OUT / "drive/RESULT.json").write_text(json.dumps({
        "paired_conditions": [{"condition": label.replace("\n", " "), **row} for label, row in zip(LABELS, data, strict=True)],
        "new_formal_tasks": 0, "new_physical_steps": 0,
    }, allow_nan=False, indent=2)+"\n")


if __name__ == "__main__":
    main()
