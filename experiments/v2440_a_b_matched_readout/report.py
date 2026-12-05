"""Summarize actually closed static, B ablation and A prospective trials."""
from collections import Counter
from datetime import datetime, timezone
import gzip
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2440_a_b_matched_readout"
A_RUN = RUNS / "v2439_a_causal_paired_navigation"
B_RUN = RUNS / "v2435_b_heldout_fixed_ablation"
WAVE = "phase-v2440-a-b-matched-readout"
A_WAVE = "phase-v2439-a-causal-paired-navigation"
FIGURE = ROOT / "docs/figures/phase_matched_ablation_and_a_navigation_20261206.png"
PAPER = ROOT / "docs/PHASE_MATCHED_ABLATION_AND_A_NAVIGATION_20261206.md"
ARMS = ("stationary", "active")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def plot(a, b):
    os.environ["MPLCONFIGDIR"] = str(OUT / "cache")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {"arrival": "#176B68", "safety_refusal": "#9A422D", "other_nonarrival": "#53657A"}
    style = {"font.size": 10.5, "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True}
    with plt.rc_context(style):
        fig, axes = plt.subplots(2, 1, figsize=(8.4, 5.5), sharex=True, layout="constrained")
        a_names = ("Stationary initial observation", "Active initial observation")
        b_names = ("Broad fixed", "Dense fixed", "Dense goal-aware")
        spec = ((axes[0], b, b_names, "B · Forecast and duration ablation"),
                (axes[1], a, a_names, "A · Prospective observation contrast"))
        maximum = max([2.7, *(row.get("terminal_distance_m", 0.) for row in (*a.values(), *b.values()))])
        for ax, rows, labels, title in spec:
            positions = list(reversed(range(len(rows))))
            for y, row in zip(positions, rows.values(), strict=True):
                outcome = row["classification"]
                if outcome in colors:
                    distance = row["terminal_distance_m"]
                    ax.barh(y, distance, height=.47, color=colors[outcome], alpha=.86)
                    ax.text(distance+.045, y, f"{distance:.3f}", va="center", color="#263B4A")
                else:
                    ax.text(.06, y, outcome.replace("_", " "), va="center", color="#53657A")
            ax.set(yticks=positions, yticklabels=labels, xlim=(0, maximum+.30), ylim=(-.55, positions[0]+.62))
            ax.set_title(title, loc="left", fontsize=12, fontweight="bold", pad=8)
            ax.axvline(.45, color="#53657A", linestyle="--", linewidth=1.1)
            ax.grid(axis="x", color="#E5EAEE")
        axes[1].set_xlabel("Measured terminal distance to goal (m)   ·   dashed line: arrival range limit")
        assert not FIGURE.exists()
        fig.savefig(FIGURE, dpi=240)
        plt.close(fig)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+2700
    while not (A_RUN / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", A_WAVE]).returncode == 0
        time.sleep(10)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(A_RUN)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase audited static, B mechanism and prospective A navigation results."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    files = [HERE / "report.py", once]

    def verified(path, tag):
        receipt = helper.receipt(tag)
        binding.bound_git(base, path, receipt)
        files.extend((receipt, path))
        return base.read(path)

    a = verified(A_RUN / "ASSIGNMENTS.json", A_WAVE+"-summary")
    b_pair = verified(B_RUN / "PAIR/drive/RESULT.json", "phase-v2435-b-heldout-fixed-ablation-comparison")
    static = verified(RUNS / "v2411_static_tracking_reserve_trial/SUMMARY/drive/RESULT.json",
                      "phase-v2411-static-tracking-reserve-summary")["directions"]
    assert b_pair["passed"] and set(a) == set(ARMS)
    a = {arm: a[arm] for arm in ARMS}
    b = {}
    labels = {"broad_fixed": "Broad fixed", "dense_fixed": "Dense fixed", "dense_goal_aware": "Dense goal-aware"}
    for key in labels:
        item = b_pair[key]
        verdict = "arrival" if item["development_pose_arrival"] else (
                  "safety_refusal" if item["termination"] == "RESERVED_STOP_EXHAUSTED" else "other_nonarrival")
        b[labels[key]] = {"classification": verdict, "terminal_distance_m": item["goal_distance_m"],
                          "physical_native": item["actual_native"], "clearance_m": item["minimum_actual_clearance_m"]}
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    packet, reset = {}, {}
    for arm, item in a.items():
        if item["classification"] in ("unexecuted", "technical_censor"):
            continue
        drive = A_RUN / arm / "visible_crossing_A/NAVIGATE/drive"
        tag = A_WAVE+f"-{arm}-physical"
        for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"):
            assert verified(drive / (name+".json"), tag)["passed"]
        result = verified(drive / "RESULT.json", tag)
        assert result["full_stop_complete"] and result["stop_native"] == 2200
        item["live_certificate_m"] = json.loads((drive / "ACTIVE_OBSERVATION.jsonl").read_text().splitlines()[-1])[
            "certificate"]["actor_m"]
        binding.bound_git(base, drive / "ACTIVE_OBSERVATION.jsonl", helper.receipt(tag))
        indexed = indexer.indexed_members(base, helper.receipt(tag), token)
        for file in ("INITIAL_STATE.npz", "SENSORS.json.gz"):
            path = drive / "vehicle" / file
            assert binding.digest(record, path) == indexed[str(path.relative_to(ROOT))]
            if file.endswith(".gz"):
                with gzip.open(path, "rt") as stream:
                    packet[arm] = json.load(stream)[0]
            else:
                with np.load(path, allow_pickle=False) as data:
                    reset[arm] = {field: data[field] for field in data.files}
    initial_matched = len(reset) == 2 and packet["stationary"] == packet["active"]
    if initial_matched:
        assert reset["stationary"].keys() == reset["active"].keys()
        initial_matched = all(np.array_equal(values, reset["active"][field]) for field, values in reset["stationary"].items())
    if len(reset) == 2:
        assert initial_matched
    counts = Counter(outcome for direction in static.values() for outcome in direction["candidates"].values())
    report = {"A": a, "A_same_initial_state_and_first_packet": initial_matched, "B": b,
              "static_counts": dict(counts), "new_physical_steps": 0, "new_formal_tasks": 0}
    record.save(OUT / "drive/RESULT.json", record.transport.encoded(report))
    plot(a, b)
    with PAPER.open("x") as stream:
        print("# Matched static and dynamic Phase evidence\n", file=stream)
        print(f"The two static tracking directions gave {counts['arrival']} arrivals and {counts['safety_refusal']} "
              "safety refusals across eight candidate assignments. Both RP-CCR-GUIDED results were identical to "
              "the common reference trajectory. RPP arrived in one direction. These outcomes evaluate tracking "
              "under the specified reference and supervisor. [Static tracking table](PHASE_VERTICAL_TRACKING_RESERVE_20261206.md)\n",
              file=stream)
        print("![Terminal distances on the audited B ablation and prospective A pair](figures/"
              "phase_matched_ablation_and_a_navigation_20261206.png)\n", file=stream)
        print("The B comparison isolates full-history forecasting at identical 2,100-step commitment and "
              "then compares 2,100 and 2,600 steps at identical dense forecasting. The corresponding "
              "whole-state prefixes contain 3,045 and 5,145 exact physical steps. "
              "[B physical breakdown](PHASE_B_HELDOUT_DURATION_ABLATION_20261206.md)\n", file=stream)
        print("| A observation | Outcome | Physical steps | Terminal distance (m) | Live actor bound (m) |",
              "| --- | --- | ---: | ---: | ---: |", sep="\n", file=stream)
        for arm, row in a.items():
            fmt = lambda key: f"{row[key]:.3f}" if key in row else "—"
            print(f"| {arm} | {row['classification'].replace('_', ' ')} | {row.get('physical_native', '—')} | "
                  f"{fmt('terminal_distance_m')} | {fmt('live_certificate_m')} |", file=stream)
        if initial_matched:
            print("\nThe prospective A arms had the same measured full reset and first packet. "
                  "Their initial observation motions differ, and the later decision uses the same live rules. "
                  "The checkpoint and command were chosen using a saved-trace developmental screen on the same task.", file=stream)
        print("\nThese fixed-course results support the reported component effects. An overall navigation "
              "ranking requires matched independent whole-planner tasks. Formal assignment counts are unchanged.",
              file=stream)
    helper.publish(base, "summary", OUT, [*files, FIGURE, PAPER])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
