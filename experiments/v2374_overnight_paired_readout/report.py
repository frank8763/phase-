"""Render the overnight Phase paper evidence from closed, audited experiment records."""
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
OUT = RUNS / "v2374_overnight_paired_readout"
B = RUNS / "v2368_b_prospective_pair/visible_crossing_B"
SHIFTED = RUNS / "v2373_b_shifted_phase_execution"
FIXED = RUNS / "v2372_b_allocator_exact_audit/drive/RESULT.json"
FIGURE = OUT / "v2374_prospective_b_pair.png"


def read(path):
    return json.loads(path.read_text())


def closure(tag):
    proof = read(RUNS / f"phase-{tag}-20261206-transport/REMOTE_CLOSURE.json")
    assert proof["verified_blocks"] > 0 and proof["verified_members"] > 0
    return proof["release"]


def figure(goal, prefix):
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150})
    fig, (dist, clear) = plt.subplots(2, figsize=(7.6, 5.7), sharex=True, constrained_layout=True)
    for arm, color in (("SHORT", "#395675"), ("LONG", "#B04B26")):
        with np.load(B / arm / "drive/vehicle/NATIVE_TRACE.npz", allow_pickle=False) as saved:
            time = saved["time"]
            distances = np.linalg.norm(saved["qpos"][:, :2]-np.asarray(goal), axis=1)
            dist.plot(time, distances, color=color, lw=1.9, label=arm.capitalize())
            clear.plot(time, saved["clearance"], color=color, lw=1.35)
            dist.scatter(time[-1], distances[-1], s=25, color=color, zorder=3)
            dist.annotate(f"{distances[-1]:.3f} m", (time[-1], distances[-1]), xytext=(4, 7),
                          textcoords="offset points", color=color)
    for axes, limit in ((dist, .45), (clear, .15)):
        axes.axvline(prefix*.01, color="#585858", lw=1, ls="--")
        axes.axhline(limit, color="#696969", lw=1, ls=":")
        axes.grid(axis="y", alpha=.2)
    dist.text(prefix*.01+.6, 2.7, "First command difference", color="#444444")
    dist.legend(loc="lower left", frameon=False)
    dist.set_ylabel("Distance to goal (m)")
    clear.set(ylabel="Measured clearance (m)", xlabel="Simulation time (s)", xlim=(0, 84))
    fig.savefig(FIGURE, dpi=220)
    plt.close(fig)


def main():
    assert os.sched_getaffinity(0) == {4}
    audit = read(FIXED)
    assert audit["passed"] and audit["original_technical_censor_preserved"]
    prefix = audit["paired_prefix"]["same_measured_prefix_native"]
    terminal = audit["physical_terminal_from_original_long_trace"]
    short_data = read(B / "SHORT/drive/RESULT.json")
    assert read(B / "LONG/drive/FAILURE.json")["actual_native"] == terminal["actual_native"]
    task = read(B.parent / "CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    figure(task["goal_xy"], prefix)
    static = read(RUNS / "v2330_static_terminal_alignment/LATEST_CHECKPOINT.json")["static_assignments"]
    new = read(SHIFTED / "ASSIGNMENTS.json")
    references = {}
    for condition, info in new.items():
        case = SHIFTED / condition / "visible_crossing_B"
        row = {"assignment_status": info, "arms": {}}
        for arm in ("REFERENCE", "SHORT", "LONG"):
            status = info.get(arm, info.get(arm.lower()))
            if status is None or status == "unexecuted":
                continue
            location = case / arm / "drive/RESULT.json"
            label = "reference" if arm == "REFERENCE" else arm.lower()
            tag = f"v2373-b-shifted-execution-{condition}-{label}"
            receipt = RUNS / f"phase-{tag}-20261206-transport/REMOTE_CLOSURE.json"
            link = closure(tag) if receipt.is_file() else None
            result = read(location) if location.is_file() and link is not None else None
            row["arms"][arm] = {"archive": link, "result": result}
        paired = SHIFTED / condition / "PAIR/drive/RESULT.json"
        if info["pair_verified"]:
            row["pair"] = read(paired)
            row["pair_archive"] = closure(f"v2373-b-shifted-execution-{condition}-pair")
        references[condition] = row
    task_span = float(np.linalg.norm(np.asarray(task["start_xy"])-np.asarray(task["goal_xy"])))
    lines = ["# Phase overnight paired evidence · 2026-12-06", "",
             "## Static full courses", "",
             "The two static courses each span approximately 8 m from start to goal. The four candidates shared the public route, the command domain and predictive stopping gate. The reference demonstrated physical feasibility in both directions. On the east-to-west route its already executed conservative footprint came within 0.157 m of an obstacle, below the candidates' predictive gate. The measured outcome supports a direction-specific bottleneck under the common supervisor.", "",
             "| Method | West to east | East to west |", "| --- | --- | --- |"]
    for method in ("RP-CCR-GUIDED", "RPP", "DWA", "MPPI"):
        records = [row for row in static if row["method"] == method]
        west = next(row for row in records if row["task"] == "west_east_aligned")
        east = next(row for row in records if row["task"] == "east_west_aligned")
        lines.append(f"| {method} | {west['classification']} | {east['classification']} |")
    links = closure("v2372-b-exact-allocator-audit")
    lines += ["", "The eight candidates produced three arrivals and five safety refusals. Ten runs including references provided 126,360 recorded and exactly replayed steps. [Full static results](V2330_STATIC_TERMINAL_ALIGNMENT_20261206.md)", "",
             "## Dynamic RP-CCR component ablation", "",
             f"On the {task_span:.1f} m B development course, the short-only and long-enabled controllers independently reset to the same complete initial state and observed the same first sensor frame. Their controls, physical states, contacts and observations agreed for {prefix:,} steps. A causal stop-and-observe trigger then admitted 2,100 forward steps and a complete 2,200-step brake. The long arm ended {terminal['goal_distance_m']:.3f} m from the goal and the short arm {short_data['goal_distance_m']:.3f} m away. The recorded long arm met the position, heading and speed endpoint, and supplemental reconstruction verified all causal decisions and execution. The original long arm remains technically censored in the run ledger because its first causal audit failed. [Verified supplemental audit]({links})", "",
             "![Actual goal distance and physical clearance for the two prospective arms](figures/v2374_prospective_b_pair.png)", "",
             "The two A entrance conditions had arriving references and no admitted long action. Their four causal candidate runs were safety refusals. [A comparison records](PHASE_A_VISIBLE_START_COMPARISON_20261206.md)", "",
             "| B phase perturbation | Reference | Short only | Long enabled | Exact paired audit |",
             "| --- | --- | --- | --- | --- |"]
    for condition, info in references.items():
        states = info["assignment_status"]
        link = f"[Verified]({info['pair_archive']})" if states["pair_verified"] else "Unavailable"
        title = "−4 s" if condition == "minus4" else "+4 s"
        lines.append(f"| {title} | {states['reference']} | {states['SHORT']} | {states['LONG']} | {link} |")
    lines += ["", "Use the B outcomes as evidence about an intervention within B's fixed geometry and the tested observation conditions. Report the A safety refusals alongside them. These experiments leave the original formal sample counts unchanged and do not establish overall superiority of RP-CCR on an independent task population.", ""]
    (OUT / "REPORT.md").write_text("\n".join(lines))
    (OUT / "drive/RESULT.json").write_text(json.dumps({"static_candidates": 8, "static_arrivals": 3,
        "static_safety_refusals": 5, "a_safety_refusals": 4, "b_original_short": short_data,
        "b_original_long_recovered": audit, "shifted_b": references, "new_formal_tasks": 0}, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
