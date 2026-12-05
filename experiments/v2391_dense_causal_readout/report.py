"""Render the measured dense-history comparison without changing physical results."""
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / "v2391_dense_causal_readout"
DENSE = RUNS / "v2390_dense_causal_prospective"
BASELINE = RUNS / "v2382_shifted_crossing_pairs"
KEY = "visible_crossing_B"
LABELS = {"minus30": "−0.30 m", "plus30": "+0.30 m"}
FIGURE = "v2391_dense_causal_continuation.png"


def read(path):
    return json.loads(path.read_text())


def main():
    assert os.sched_getaffinity(0) == {4}
    states = read(DENSE / "ASSIGNMENTS.json")
    cases = {}
    for condition, state in states.items():
        if state["pair_verified"]:
            result = read(DENSE / condition / "PAIR/drive/RESULT.json")
            assert result["passed"] and result["old_arm_not_reexecuted"]
            cases[condition] = result
    if cases:
        plot(cases)
    lines = ["# Denser causal continuation on two transferred B crossings", "",
             "The spatially shifted cases share the same physical course and sensing seed within each pair. The original method used 32-beam noisy scans and a short or fixed-duration continuation under a bounded speed and acceleration forecast. The new method retains the actual scan cadence and adds a denser causal history under a declared periodic class, along with goal-aware duration selection. Both use the original physical, predictive, state-replay and complete-stop rules.", "",
             "| Crossing shift | Original arm terminal distance m | Dense arm terminal distance m | Dense physical classification | Common native steps |",
             "| --- | ---: | ---: | --- | ---: |"]
    for condition, state in states.items():
        if condition not in cases:
            lines.append(f"| {LABELS[condition]} | — | — | {state['physical']} | — |")
            continue
        pair = cases[condition]
        old, new = pair["arms"]["original_long"], pair["arms"]["dense_goal_aware"]
        lines.append(f"| {LABELS[condition]} | {old['goal_distance_m']:.3f} | {new['goal_distance_m']:.3f} | {state['physical']} | {pair['shared_prefix']['same_measured_prefix_native']} |")
    if cases:
        lines += ["", f"![Measured goal distance in the two shift conditions](figures/{FIGURE})"]
    for condition, pair in cases.items():
        action = pair["selected_dense_certificate"]
        if action:
            lines += ["", f"At {LABELS[condition]}, the new policy first changed the issued request at native step {action['native_tick']}. It selected {action['pulse_native']:,} forward steps and a full 2,200-step stop. For that same motion, the broad forecast gave {action['broad_actor_m']:.6f} m and the dense periodic forecast gave {action['actor_m']:.6f} m. The predictive acceptance floor remained {action['floor_m']:.6f} m."]
    lines += ["", "This comparison supports conclusions about the declared periodic actor class and these two shifted development cases. The broader question of independent task-population performance remains open. The original stored baselines and technical censors are preserved. The formal comparison receives zero additional assignments. [Original paired results](PHASE_OVERNIGHT_MECHANISM_RESULTS_20261206.md)", ""]
    (OUT / "REPORT.md").write_text("\n".join(lines))
    (OUT / "drive/RESULT.json").write_text(json.dumps({"physical_states": states, "verified_dense_comparisons": cases,
          "new_formal_tasks": 0, "new_physical_steps_in_readout": 0}, indent=2, allow_nan=False)+"\n")


def plot(cases):
    plt.rcParams.update({"font.size": 10, "axes.spines.right": False, "axes.spines.top": False})
    figure, axes = plt.subplots(1, len(cases), figsize=(4.9*len(cases), 3.6), squeeze=False, constrained_layout=True)
    for axis, (condition, pair) in zip(axes[0], cases.items(), strict=True):
        task = read(DENSE / condition / "CANDIDATE_TASKS.json")["tasks"][KEY]
        for folder, arm, label, color in ((BASELINE, "LONG", "Original forecast", "#395675"), (DENSE, "DENSE", "Dense causal history", "#B04B26")):
            path = folder / condition / KEY / arm / "drive/vehicle/NATIVE_TRACE.npz"
            with np.load(path, allow_pickle=False) as trace:
                time = trace["time"]
                distance = np.linalg.norm(trace["qpos"][:, :2]-np.asarray(task["goal_xy"]), axis=1)
                axis.plot(time, distance, label=label, color=color, linewidth=1.8)
                axis.scatter(time[-1], distance[-1], color=color, s=26, zorder=3)
        change = pair["shared_prefix"]["first_different_request_native"]
        if change is not None:
            axis.axvline(change*.01, color="#555555", ls="--", lw=1)
        axis.axhline(.45, color="#666666", ls=":", lw=1)
        axis.set(title=f"Crossing shift {LABELS[condition]}", xlabel="Simulation time (s)", ylabel="Distance to goal (m)", ylim=(0, 3.05))
        axis.grid(axis="y", alpha=.2)
    axes[0, 0].legend(frameon=False, loc="lower left")
    figure.savefig(OUT / FIGURE, dpi=230)
    plt.close(figure)


if __name__ == "__main__":
    main()
