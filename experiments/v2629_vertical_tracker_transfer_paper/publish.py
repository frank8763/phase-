"""Bind, plot and archive two-phase transfer evidence from the original ledgers."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
NATIVE = RUNS / "v2599_vertical_native_matched_commitment"
SCREEN = RUNS / "v2626_vertical_rpccr_fixed_tracker_pair"
PHYSICAL = RUNS / "v2627_vertical_rpccr_tracker_transfer_physical"
STATIC = RUNS / "v2628_heldout_static_signed_geometry"
WAVE = "phase-v2629-vertical-tracker-transfer-paper"
PHASES = ("east", "west")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait_for(path, service):
    while not (path / "QUEUE_EXIT").is_file():
        state = subprocess.run(["systemctl", "--user", "is-active", "--quiet", service])
        if state.returncode:
            raise RuntimeError(f"{service} ended without its terminal queue record")
        time.sleep(10)


def plot(rows, path):
    matplotlib.rcParams.update({"svg.hashsalt": "phase-v2629", "font.size": 8, "svg.fonttype": "none"})
    figure, (prediction, terminal) = plt.subplots(1, 2, figsize=(7.15, 3.0))
    labels = [phase.title() for phase in PHASES]
    x = list(range(len(labels)))
    palette = {"original": "#9a5645", "tracker": "#27665e", "root": "#7d8192"}
    for offset, key, color, heading in ((-.14, "original_lower_m", palette["original"], "Original follower"),
                                        (.14, "tracker_lower_m", palette["tracker"], "Fixed tracker")):
        values = [rows[phase][key] for phase in PHASES]
        slots = [(index + offset, value) for index, value in zip(x, values, strict=True) if value is not None]
        if slots:
            xx, yy = zip(*slots)
            prediction.plot(xx, yy, "o", color=color, markersize=6, label=heading)
    prediction.axhline(.243534210, color="#46515a", lw=.9, ls="--", label="Prediction floor")
    prediction.set(title="Modeled static clearance", ylabel="Lower bound (m)", xticks=x, xticklabels=labels)
    prediction.set_xlim(-.42, 1.42)
    prediction.legend(loc="best", frameon=False)
    for index, phase in enumerate(PHASES):
        row = rows[phase]
        y = row["root_distance_m"]
        terminal.scatter(index, y, color=palette["root"], marker="s", s=30, label="Measured stop" if index == 0 else None)
        if row["terminal_distance_m"] is not None:
            measured = row["terminal_distance_m"]
            terminal.plot([index, index], [measured, y], color="#bdc8ce", linewidth=1.2, zorder=1)
            terminal.scatter(index, measured, color=palette["tracker"], s=42,
                             label="After tracking and brake" if index == 0 else None, zorder=3)
            terminal.annotate(f"{measured:.3f}", (index, measured), xytext=(8, 5), textcoords="offset points")
    terminal.axhline(.45, color="#46515a", lw=.9, ls="--", label="Goal distance cutoff")
    terminal.set(title="Measured distance to goal", ylabel="Distance (m)", xticks=x, xticklabels=labels)
    terminal.set_xlim(-.42, 1.42)
    terminal.set_ylim(bottom=0.)
    terminal.legend(loc="center", frameon=False)
    for axes in (prediction, terminal):
        axes.spines[["right", "top"]].set_visible(False)
        axes.grid(axis="y", alpha=.18)
        axes.set_axisbelow(True)
    figure.tight_layout(w_pad=2.4)
    figure.savefig(path, metadata={"Date": None})
    plt.close(figure)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_for(PHYSICAL, "phase-v2627-vertical-rpccr-tracker-transfer-physical.service")
    wait_for(STATIC, "phase-v2628-heldout-static-signed-geometry.service")
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (NATIVE, SCREEN, PHYSICAL):
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    table = ROOT / "docs/PHASE_VERTICAL_NATIVE_MATCHED_COMMITMENT_20261206.md"
    manuscript = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"
    files = [HERE / "PROTOCOL.md", HERE / "publish.py", table, manuscript]

    def bind(tag, paths):
        receipt = helper.receipt(tag)
        for path in paths:
            binder.bound_git(base, path, receipt)
        files.extend((receipt, *paths))
        return base.read(receipt)["release"]

    model_path = SCREEN / "drive/RESULT.json"
    screen_link = bind("phase-v2626-vertical-rpccr-fixed-tracker-pair-readout", [model_path])
    summary_path = PHYSICAL / "SUMMARY/drive/RESULT.json"
    summary_link = bind("phase-v2627-vertical-rpccr-tracker-transfer-physical-summary", [summary_path])
    baseline_path = NATIVE / "SUMMARY/drive/RESULT.json"
    bind("phase-v2599-vertical-native-matched-commitment-summary", [baseline_path])
    original = base.read(baseline_path)["arms"]
    model = base.read(model_path)["phases"]
    summary = base.read(summary_path)
    assert summary["new_formal_assignments"] == 0
    rows = {}
    for phase in PHASES:
        model_row = model[phase]
        measured = summary["arms"][phase]
        classification = measured["classification"]
        root = original[f"{phase}-rp-ccr"]
        row = {
            "classification": classification, "model_qualified": model_row.get("qualified", False),
            "root_distance_m": root["terminal_distance_m"], "root_native": root["physical_steps"],
            "original_lower_m": model_row.get("original_shared_follower", {}).get("proof", {}).get("static_lower_m"),
            "tracker_lower_m": model_row.get("frozen_tracker", {}).get("proof", {}).get("static_lower_m"),
            "terminal_distance_m": None, "recorded_native": None, "reserve_m": None,
        }
        scope = PHYSICAL / phase / "drive"
        if (scope / "RESULT.json").is_file():
            paths = [scope / (name + ".json") for name in
                     ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
            bind(f"phase-v2627-vertical-rpccr-tracker-transfer-physical-{phase}-physical", paths)
            result, replay, physical, causal, trajectory = (base.read(path) for path in paths)
            assert result == measured and all(evidence["passed"] for evidence in (result, replay, physical, causal, trajectory))
            assert result["matched_prefix_native"] == root["physical_steps"] == model_row["root_native"]
            assert result["physical_steps"] == replay["replay_native"] == causal["physical_steps"]
            assert result["stop_native"] == trajectory["full_stop_native"] == 2200 and result["replay_error"] == 0.
            row.update(terminal_distance_m=result["terminal_distance_m"], recorded_native=result["physical_steps"],
                       reserve_m=causal["new_segment_reserve_m"])
        elif classification == "technical_censor":
            bind(f"phase-v2627-vertical-rpccr-tracker-transfer-physical-{phase}-physical", [scope / "FAILURE.json"])
        else:
            assert classification == "unexecuted"
        rows[phase] = row

    out = OUT / "drive"
    out.mkdir()
    vector = out / "SHARED_TRACKER_TRANSFER.svg"
    plot(rows, vector)
    titles = {"strict_arrival": "Strict arrival", "safety_refusal": "Safety refusal",
              "other_nonarrival": "Bounded nonarrival", "technical_censor": "Technical censor", "unexecuted": "Unexecuted"}
    counts = {key: sum(row["classification"] == key for row in rows.values()) for key in titles}

    def number(value):
        return "—" if value is None else f"{value:.6f}"

    lines = ["\n## Shared tracker transfer after two RP-CCR prefixes", "",
             "Both conditions were registered before transfer. The fixed tracker used the same 0.08 m/s request and 0.18 m response length in the two recorded actor phases. The reference and fixed tracker used the same predictor, clearance reserve and braking tail. The trajectories used one reserved layout.",
             "", "| Actor phase | Original predicted static floor (m) | Fixed tracker predicted static floor (m) | Audited terminal distance (m) | New-segment reserve (m) | Outcome |",
             "| --- | ---: | ---: | ---: | ---: | --- |"]
    for phase, row in rows.items():
        values = [number(row[key]) for key in ("original_lower_m", "tracker_lower_m", "terminal_distance_m", "reserve_m")]
        lines.append("| " + " | ".join([phase.title(), *values, titles[row["classification"]]]) + " |")
    note = (
        f"The separate recovery wave produced {counts['strict_arrival']} strict arrivals, {counts['safety_refusal']} safety refusals, "
        f"{counts['other_nonarrival']} bounded nonarrivals, {counts['technical_censor']} technical censors and {counts['unexecuted']} unexecuted arms. "
        "Every audited continuation uses an exact RP-CCR prefix followed by the common shared tracker and full brake. "
        "The conditional transfer uses one layout and adds zero formal assignments."
    )
    lines.extend(("", note, "", f"[Model transfer]({screen_link}) · [Physical dispositions and archives]({summary_link})", ""))
    original_table = table.read_text()
    original_manuscript = manuscript.read_text()
    assert "## Shared tracker transfer after two RP-CCR prefixes" not in original_table
    assert original_manuscript.count("## 7. Discussion\n") == 1
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    table.write_text(original_table + "\n".join(lines) + "\n")
    figure = ("![Static forecast and measured terminal distance in two actor phases]"
              "(../../../runs/v2629_vertical_tracker_transfer_paper/drive/SHARED_TRACKER_TRANSFER.svg)\n\n"
              "**Figure 4.** The left panel compares the two static forecast lower bounds at each measured start. "
              "The right panel shows measured distances before and after the audited continuation. "
              "Strict arrival also uses the original heading and terminal speed criteria.\n\n")
    manuscript.write_text(original_manuscript.replace(
        "## 7. Discussion\n", note +
        " [Two-phase shared tracker transfer](../../PHASE_VERTICAL_NATIVE_MATCHED_COMMITMENT_20261206.md#shared-tracker-transfer-after-two-rp-ccr-prefixes)\n\n" +
        figure + "## 7. Discussion\n"))
    result = out / "RESULT.json"
    record.save(result, record.transport.encoded({
        "passed": True, "rows": rows, "counts": counts, "new_formal_assignments": 0, "new_physical_steps": 0}))
    closure = helper.publish(base, "readout", OUT, [*files, once, vector])
    for path in (table, manuscript, result, vector):
        binder.bound_git(base, path, closure)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
