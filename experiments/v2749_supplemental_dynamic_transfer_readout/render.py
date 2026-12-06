"""Measure the paired contrasts and render the six stopped-distance panels."""
import hashlib
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from dispatch import EXP, FIGURE, LAYOUTS, METHODS, OUT, PHASES, ROOT, VALID, contrasts, counts, load


LABELS = ("RP-CCR", "Axis only", "RPP", "DWA", "MPPI")
TITLES = {"south": "South", "west": "West", "north_offset": "North offset"}


def render(arms):
    plt.rcParams.update({"font.size": 8, "svg.fonttype": "none"})
    fig, axes = plt.subplots(3, 2, figsize=(8.1, 6.7), sharex=True, layout="constrained")
    markers = {"strict_arrival": "o", "safety_refusal": "s", "other_nonarrival": "D"}
    colors = {"strict_arrival": "#126961", "safety_refusal": "#8B5B32", "other_nonarrival": "#48657B"}
    distances = [row["terminal_distance_m"] for scope in arms.values() for row in scope.values() if row["classification"] in VALID]
    farthest = max(distances, default=1.)
    maximum = max(1., math.ceil((farthest + .1) * 2) / 2)
    for line, layout in enumerate(LAYOUTS):
        for col, phase in enumerate(PHASES[layout]):
            ax = axes[line, col]
            ax.axvline(.45, color="#6B7275", linewidth=.8, linestyle="--")
            for position, method in enumerate(METHODS):
                row = arms[layout][f"{phase}-{method}"]
                event = row["classification"]
                if event in VALID:
                    distance = row["terminal_distance_m"]
                    ax.hlines(position, 0., distance, color=colors[event], linewidth=1.2, alpha=.75)
                    ax.scatter(distance, position, marker=markers[event], color=colors[event], s=20, zorder=3)
                else:
                    ax.text(.48, position, event.replace("_", " "), va="center", color="#525B60")
            ax.set(yticks=range(5), yticklabels=LABELS if col == 0 else [], ylim=(4.5, -.5), xlim=(-.04, maximum))
            ax.set_title(f"{TITLES[layout]}, {phase} phase", loc="left", fontsize=9)
            ax.spines[["top", "right", "left"]].set_visible(False)
            ax.tick_params(axis="y", length=0)
            if line == 2:
                ax.set_xlabel("Stopped distance from goal (m)")
    fig.savefig(FIGURE, metadata={"Date": None})
    plt.close(fig)


def baseline_contrasts(arms, phase):
    full = arms[f"{phase}-rp-ccr"]
    values = {}
    for method in ("rpp", "dwa", "mppi"):
        baseline = arms[f"{phase}-{method}"]
        valid = full["classification"] in VALID and baseline["classification"] in VALID
        values[method] = {
            "available": valid,
            "arrival_difference": int(full["classification"] == "strict_arrival") -
                                  int(baseline["classification"] == "strict_arrival") if valid else None,
            "terminal_distance_reduction_m": baseline["terminal_distance_m"] - full["terminal_distance_m"] if valid else None,
        }
    return values


def main():
    assert os.sched_getaffinity(0) == {4}
    inputs = json.loads((OUT / "INPUTS.json").read_bytes())
    for name, expected in inputs["sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
    prior = load(EXP / "v2735_dynamic_layout_transfer_readout/render.py", "phase_v2749_same_input_reader")
    arms = inputs["arms"]
    mechanisms, baselines = {}, {}
    for layout in LAYOUTS:
        mechanisms[layout] = {}
        baselines[layout] = {}
        for phase in PHASES[layout]:
            labels = (f"{phase}-rp-ccr", f"{phase}-rp-ccr-axis")
            verified = all(label in inputs["drives"][layout] for label in labels)
            mechanisms[layout][phase] = prior.mechanism(*(ROOT / inputs["drives"][layout][label] for label in labels)) if verified else None
            baselines[layout][phase] = baseline_contrasts(arms[layout], phase)
    outcome = {"arms": arms, "counts": {key: counts(rows) for key, rows in arms.items()},
               "paired": {key: contrasts(rows, PHASES[key]) for key, rows in arms.items()},
               "ablation_mechanisms": mechanisms, "baseline_contrasts": baselines, "layout_units": len(LAYOUTS),
               "new_physical_steps": 0, "new_solver_calls": 0}
    drive = OUT / "drive"
    drive.mkdir()
    (drive / "RESULT.json").write_text(json.dumps(outcome, indent=2, allow_nan=False) + "\n")
    render(arms)


if __name__ == "__main__":
    main()
