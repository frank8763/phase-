"""Draw the two measured crossing-branch trajectories and bind their evidence."""
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
OUT = RUNS / "v2350_crossing_evidence_readout"
FIGURE = ROOT / "docs/figures/v2348_measured_crossing_branches.png"
CASES = (
    ("π/2 · reference-root branch", "v2335_dynamic_axis_audit_recovery", "v2346_crossing_certified_refuge_branch",
     "LONG-REFUGE", "phase-v2346-crossing-certified-refuge-branch"),
    ("3π/2 · causal parked-root branch", "v2332_dynamic_alternate_phase", "v2348_causal_parked_crossing_branch",
     "CAUSAL-LONG-REFUGE", "phase-v2348-causal-parked-crossing-branch"),
)


def read(path):
    return json.loads(path.read_text())


def sample(ax, case):
    title, short, long, method, tag = case
    original = RUNS / short / "visible_crossing_B/RP-CCR-AXIS/drive"
    branch = RUNS / long / "visible_crossing_B" / method / "drive"
    receipt = read(RUNS / (tag+"-20261206-transport") / "REMOTE_CLOSURE.json")
    result, replay, audit = [read(branch / name) for name in ("RESULT.json", "REPLAY.json", "BRANCH_AUDIT.json")]
    assert replay["passed"] and audit["passed"] and receipt["verified_members"] > 0
    with np.load(original / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as old, np.load(
        branch / "vehicle/NATIVE_TRACE.npz", allow_pickle=False,
    ) as path:
        begin = result["historical_prefix_native"]
        stop = result["normal_native"]
        same = np.array_equal(old["qpos"][:begin], path["qpos"][:begin])
        ax.plot(path["time"][:begin], path["qpos"][:begin, 0], color="#64748b", linewidth=2.6, label="Reproduced prefix")
        ax.plot(old["time"], old["qpos"][:, 0], color="#9a4d26", linestyle=(0, (4, 2)), linewidth=1.5, label="Original causal short control")
        ax.plot(path["time"][begin-1:stop], path["qpos"][begin-1:stop, 0], color="#155e75", linewidth=2.5, label="New certified forward action")
        ax.plot(path["time"][stop-1:], path["qpos"][stop-1:, 0], color="#155e75", linewidth=2.5, alpha=.48, label="New complete 22 s stop")
        ax.plot(path["time"][-1], path["qpos"][-1, 0], marker="o", color="#155e75", markersize=5)
        ax.axvline(path["time"][begin-1], color="#64748b", linestyle=":", linewidth=1)
        ax.axvline(path["time"][stop-1], color="#155e75", linestyle=":", linewidth=1)
    ax.axhline(-2.45, color="#94a3b8", linewidth=.9, linestyle=":")
    ax.text(1, -2.42, "Actor crossing line", color="#475569", fontsize=8, va="bottom")
    ax.set_title(title, loc="left", fontsize=12, color="#0e2333", fontweight="bold")
    ax.set_ylabel("Vehicle x (m)")
    ax.set_ylim(-4.12, -1.45)
    ax.grid(axis="y", color="#e1e7eb", linewidth=.7)
    for name in ("right", "top"):
        ax.spines[name].set_visible(False)
    note = (f"Final position error {result['goal_distance_m']:.3f} m\n"
            f"Full stop retained · {int(replay['replay_native']):,} exact replay steps")
    ax.text(.988, .06, note, transform=ax.transAxes, color="#0e2333", ha="right", va="bottom", fontsize=8)
    return {"phase": title, "same_prefix_as_original_causal_short_control": same, "terminal": result,
            "branch_audit": audit, "replay": replay, "release": receipt["release"]}


def main():
    assert os.sched_getaffinity(0) == {4}
    fig, axs = plt.subplots(2, 1, figsize=(9.7, 6.25), sharex=True)
    result = [sample(ax, case) for ax, case in zip(axs, CASES, strict=True)]
    axs[-1].set_xlim(0, 81)
    axs[-1].set_xlabel("Simulated time (s)")
    handles, labels = axs[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncols=2, frameon=False, bbox_to_anchor=(.55, 1.002), fontsize=8.5)
    fig.subplots_adjust(top=.88, bottom=.1, left=.105, right=.96, hspace=.28)
    assert not FIGURE.exists()
    fig.savefig(FIGURE, dpi=190, facecolor="white")
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"new_physical_steps": 0, "formal_tasks": 0, "actual_branches": result}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
