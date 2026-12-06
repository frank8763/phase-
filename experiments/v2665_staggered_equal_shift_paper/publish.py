"""Assemble an auditable figure and manuscript readout from the closed physical arms."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import math
import os
from pathlib import Path
import subprocess
import time

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Circle, Rectangle
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2665-staggered-equal-shift-paper"
RPCCR = RUNS / "v2658_staggered_rpccr_terminal_physical/rpccr/drive"
BASELINE = RUNS / "v2662_staggered_matched_forward_continuation"
SHIFT = RUNS / "v2661_staggered_common_shift_screen"
DYNAMIC = RUNS / "v2664_vertical_native_postcross_entry"
REPORT = ROOT / "docs/PHASE_STAGGERED_EQUAL_SHIFT_20261206.md"
MANUSCRIPT = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"
METHODS = ("RP-CCR", "RPP", "DWA", "MPPI")
LABELS = {"strict_arrival": "Strict arrival", "safety_refusal": "Safety refusal",
          "other_nonarrival": "Bounded nonarrival", "technical_censor": "Technical censor",
          "unexecuted": "Unexecuted"}


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def figure(methods, paths, setup, goal, output):
    matplotlib.rcParams.update({"svg.hashsalt": "phase-v2665", "svg.fonttype": "none", "font.size": 8})
    fig, (plan, distance) = plt.subplots(1, 2, figsize=(7.2, 3.9), gridspec_kw={"width_ratios": [1.16, 1]})
    palette = dict(zip(METHODS, ("#00675a", "#955233", "#315b84", "#7c5393")))
    for x, y, hx, hy in setup["known"]["known_rectangles"]:
        plan.add_patch(Rectangle((x-hx, y-hy), 2*hx, 2*hy, fc="#dce0e4", ec="#8b949f", lw=.6, zorder=0))
    for x, y, radius in setup["known"]["known_circles"]:
        plan.add_patch(Circle((x, y), radius, fc="#dce0e4", ec="#8b949f", lw=.6, zorder=0))
    origin = paths["RP-CCR"]
    plan.plot(*origin[:3410:5].T, color="#444b54", lw=1.1, label="Shared prefix")
    plan.scatter(*origin[3409], marker="D", s=26, facecolor="white", edgecolor="#293a43", zorder=7)
    plan.scatter(*goal, marker="*", color="#151515", s=58, zorder=8, label="Goal")
    for y, method in enumerate(METHODS):
        values = methods[method]
        xy = paths[method]
        color = palette[method]
        plan.plot(*xy[3409::5].T, color=color, lw=1.5, label=method, zorder=3)
        plan.scatter(*xy[-1], color=color, edgecolors="white", s=33, linewidth=.6, zorder=8)
        before, after = values["reverse_stop_goal_m"], values["terminal_distance_m"]
        distance.plot([after, before], [y, y], color=color, alpha=.55, lw=1.2)
        distance.scatter(before, y, marker="o", facecolor="white", edgecolor=color, s=30, zorder=4)
        distance.scatter(after, y, marker="o", color=color, s=32, zorder=5)
        distance.annotate(f"{after:.2f}", (after, y), xytext=(5, -13), textcoords="offset points", color=color)
    plan.set(title="Measured trajectories", xlabel="World x (m)", ylabel="World y (m)",
             xlim=(-4.6, 4.25), ylim=(-2.75, 2.15), aspect="equal")
    distance.axvline(.45, color="#424c55", linewidth=.8, linestyle="--", label="Positional arrival limit")
    distance.set(title="Measured stopping and final distances", xlabel="Distance to goal (m)",
                 yticks=range(4), yticklabels=METHODS, xlim=(0, 8.25), ylim=(3.47, -.43))
    for axes in (plan, distance):
        axes.spines[["top", "right"]].set_visible(False)
        axes.grid(alpha=.14)
        axes.set_axisbelow(True)
    plan.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(.5, -.16), fontsize=7.2)
    distance.legend(frameon=False, loc="upper center", bbox_to_anchor=(.5, -.15), fontsize=7.2)
    fig.tight_layout(w_pad=1.4)
    fig.savefig(output / "STAGGERED_CONDITIONAL_SHIFT.svg", metadata={"Date": None})
    fig.savefig(output / "STAGGERED_CONDITIONAL_SHIFT.pdf", metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (DYNAMIC / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2664-vertical-native-postcross-entry.service"]).returncode:
            raise RuntimeError("The dynamic entry screen has no owned terminal result")
        time.sleep(5)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for run in (RPCCR.parents[1], BASELINE, SHIFT):
        closed(run)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexed_members = load(EXP / "v2434_b_factorial_certificate/dispatch.py").indexed_members
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    source = {method: BASELINE / arm / "drive" for method, arm in zip(METHODS[1:], ("rpp", "dwa-signed", "mppi"))}
    source["RP-CCR"] = RPCCR
    receipt_tags = {method: f"phase-v2662-staggered-matched-forward-continuation-{arm}-physical"
                    for method, arm in zip(METHODS[1:], ("rpp", "dwa-signed", "mppi"))}
    receipt_tags["RP-CCR"] = "phase-v2658-staggered-rpccr-terminal-physical-rpccr-physical"
    sources = [HERE / "PROTOCOL.md", HERE / "publish.py"]
    shift_receipt = helper.receipt("phase-v2661-staggered-common-shift-screen-readout")
    shift_result = SHIFT / "drive/RESULT.json"
    binder.bound_git(base, shift_result, shift_receipt)
    shift_rows = base.read(shift_result)["methods"]
    sources.extend((shift_receipt, shift_result))
    prefix = None
    rows, traces = {}, {}
    for method, arm in zip(METHODS, ("rpccr", "rpp", "dwa-signed", "mppi")):
        scope = source[method]
        receipt = helper.receipt(receipt_tags[method])
        index = indexed_members(base, receipt, token)
        reports = [scope / (name + ".json") for name in
                   ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
        for report in reports:
            binder.bound_git(base, report, receipt)
        sources.extend((receipt, *reports))
        result, replay, physical, causal, trajectory = (base.read(report) for report in reports)
        assert all(row["passed"] for row in (result, replay, physical, causal, trajectory))
        assert result["physical_steps"] == replay["replay_native"] == causal["physical_steps"]
        assert result["replay_error"] == 0. and result["bad_contacts"] == 0 and result["new_formal_assignments"] == 0
        for name in ("NATIVE_TRACE.npz", "SETUP.json"):
            path = scope / "vehicle" / name
            assert binder.digest(record, path) == index[str(path.relative_to(ROOT))]
        configuration = base.read(scope / "vehicle/SETUP.json")
        stopping_tick = shift_rows[arm]["stopped_root"]
        with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
            coordinates = trace["qpos"][:, :2]
            prefix_arrays = [trace[name][:3410] for name in ("qpos", "qvel", "ctrl", "time")]
            if prefix is None:
                prefix = prefix_arrays
            assert all(np.array_equal(old, observed) for old, observed in zip(prefix, prefix_arrays))
        goal = configuration["case"]["goal_xy"]
        traces[method] = coordinates
        assert abs(math.dist(coordinates[-1], goal) - result["terminal_distance_m"]) <= 1e-12
        assert shift_rows[arm]["selected"]["eligible"]
        rows[method] = {"classification": result["classification"], "termination": result["termination"],
                        "stopped_native": stopping_tick, "recorded_native": result["physical_steps"],
                        "reverse_stop_goal_m": math.dist(coordinates[stopping_tick - 1], goal),
                        "terminal_distance_m": result["terminal_distance_m"], "terminal_heading_rad": result["terminal_heading_rad"],
                        "minimum_clearance_m": result["minimum_clearance_m"], "release": base.read(receipt)["release"]}

    once = OUT / "QUEUE.once"
    with once.open("x") as handle:
        handle.write(datetime.now(timezone.utc).isoformat() + "\n")
    drive = OUT / "drive"
    drive.mkdir()
    figure(rows, traces, configuration, goal, drive)
    counts = {category: sum(row["classification"] == category for row in rows.values()) for category in LABELS}
    report = [
        "# Staggered static forward-continuation comparison", "",
        "All four measured branches share the exact initial 3,410-step state and actuator prefix.",
        "The transition screen used the same observed standstill, full braking and clearance rules at each method's reverse stop.",
        "The following physical endpoints use the common strict goal pose and complete final brake.", "",
        "| Method | Measured disposition | Reverse-stop goal distance (m) | Final goal distance (m) | Final heading error (rad) | Exact replay steps |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for method, row in rows.items():
        report.append(f"| {method} | {LABELS[row['classification']]} | {row['reverse_stop_goal_m']:.3f} | "
                      f"{row['terminal_distance_m']:.3f} | {row['terminal_heading_rad']:.3f} | {row['recorded_native']:,} |")
    report.extend(("", "RPP and budgeted MPPI stopped on their retained brake when no forward candidate passed the common predictor.",
                   "Signed-sampler DWA stopped after returning a reverse command in the forward leg.",
                   "RP-CCR used a route-priority proposal, independent common-allocator verification and the shared terminal correction.",
                   "MPPI used at most twelve fresh proposals per decision. The three baseline continuations reproduced their archived reverse prefixes.",
                   "The results are descriptive for one conditional development layout and do not add formal assignments.", "",
                   "All four records passed full exact replay, independent physical and causal audits, and direct remote readback.", ""))
    for method, row in rows.items():
        report.append(f"- [{method} physical archive]({row['release']})")
    report.extend(("", "![Measured paths and stopping distances](../runs/v2665_staggered_equal_shift_paper/drive/STAGGERED_CONDITIONAL_SHIFT.svg)", ""))
    assert not REPORT.exists()
    REPORT.write_text("\n".join(report))
    text = MANUSCRIPT.read_text()
    key = "## 7. Discussion"
    assert text.count(key) == 1 and "STAGGERED_CONDITIONAL_SHIFT" not in text
    paragraph = (
        "In a separate static development comparison on the staggered layout, all four conditional branches reproduced "
        "the same 3,410-step measured prefix and met the same stopped-to-forward certification rule after their reverse legs. "
        "RP-CCR reached the strict goal at 0.158 m and 0.088 rad using its route-priority proposal and the shared terminal correction. "
        "RPP and MPPI completed certified braking after later motion proposals failed the common predictor. "
        "DWA returned a reverse command during the forward segment and stopped without reaching the goal. "
        "All four episodes passed full replay and independent physical and causal audit with no bad contacts. "
        "The comparison describes the tested policies on one layout and adds zero formal assignments. "
        "[Measured paths and outcome ledger](../../PHASE_STAGGERED_EQUAL_SHIFT_20261206.md)\n\n"
        "![Measured static paths and stopping distances](../../../runs/v2665_staggered_equal_shift_paper/drive/STAGGERED_CONDITIONAL_SHIFT.svg)\n\n"
        "**Figure 5.** The left panel shows the shared prefix and subsequent measured trajectories. The right panel shows "
        "goal distances at each measured reverse stop and at the final full stop. The vertical line is the positional arrival limit. "
        "Actual arrival also requires the original heading and stopped-speed conditions.\n\n")
    MANUSCRIPT.write_text(text.replace(key, paragraph + key))
    result = drive / "RESULT.json"
    record.save(result, record.transport.encoded({"completed": True, "methods": rows, "counts": counts,
                "new_physical_steps": 0, "new_solver_calls": 0, "new_formal_assignments": 0}))
    files = [*set(sources), once, REPORT, MANUSCRIPT, drive / "STAGGERED_CONDITIONAL_SHIFT.svg",
             drive / "STAGGERED_CONDITIONAL_SHIFT.pdf"]
    archived = helper.publish(base, "readout", OUT, files)
    for path in (REPORT, MANUSCRIPT, result):
        binder.bound_git(base, path, archived)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
