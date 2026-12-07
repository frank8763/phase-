"""Render the six archived dynamic comparisons as matched phase outcomes."""

import importlib.util
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
READOUT = ROOT / "experiments/v2830_dynamic_comparison_paper/readout.py"
METHODS = ("RP-CCR", "Axis-only\nRP-CCR", "RPP", "DWA", "MPPI")
DISPLAY = {
    "strict_arrival": ("A", "#00786A", "#FFFFFF", "Strict stopped arrival"),
    "safety_refusal": ("R", "#F4CE7F", "#161616", "Safety refusal"),
    "other_nonarrival": ("N", "#DCE8F0", "#161616", "Bounded nonarrival"),
    "technical_censor": ("C", "#DAC9E7", "#161616", "Technical censor"),
    "unexecuted": ("U", "#FFFFFF", "#161616", "Unexecuted"),
}


def main():
    spec = importlib.util.spec_from_file_location("phase_v2830", READOUT)
    source = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(source)
    expected = source.read(source.OUT / "drive/RESULT.json")["layouts"]
    assert source.summarize() == expected

    plt.rcParams.update({"font.size": 9, "pdf.fonttype": 42, "svg.fonttype": "none"})
    fig, ax = plt.subplots(figsize=(7.5, 5.8))
    fig.subplots_adjust(left=.31, right=.97, top=.90, bottom=.14)

    shown = set()
    arrivals = [0] * len(METHODS)
    y = 0
    for layout, (scope, _, phases) in source.SCOPES.items():
        arms = source.read(source.RUNS / scope / "RESULT.json")["arms"]
        ax.text(-1.12, y + .5, layout, ha="right", va="center")
        for phase in phases:
            ax.text(-.49, y, phase, ha="right", va="center", color="#474747")
            for x, method in enumerate(source.METHODS):
                outcome = arms[f"{phase}-{method}"]["classification"]
                letter, fill, ink, _ = DISPLAY[outcome]
                shown.add(outcome)
                arrivals[x] += outcome == "strict_arrival"
                ax.add_patch(Rectangle((x - .36, y - .36), .72, .72, facecolor=fill, edgecolor="#9BA4A8", linewidth=.35))
                ax.text(x, y, letter, ha="center", va="center", color=ink, weight="bold")
            y += 1
        if y < 12:
            ax.axhline(y - .5, color="#E5E5E5", linewidth=.65)

    assert arrivals == [5, 3, 3, 0, 0]
    ax.axhline(y - .45, color="#9BA4A8", linewidth=.75)
    ax.text(-.49, y + .18, "Strict arrivals", ha="right", va="center", weight="bold")
    for x, count in enumerate(arrivals):
        ax.text(x, y + .18, f"{count}/12", ha="center", va="center", weight="bold")

    ax.set_xlim(-.55, len(METHODS) - .55)
    ax.set_ylim(y + .65, -.55)
    ax.set_yticks([])
    ax.set_xticks(range(len(METHODS)), METHODS)
    ax.xaxis.tick_top()
    ax.tick_params(axis="x", length=0, pad=6)
    for spine in ax.spines.values():
        spine.set_visible(False)
    legend = [Patch(facecolor=fill, label=f"{letter}  {label}")
              for outcome, (letter, fill, _, label) in DISPLAY.items() if outcome in shown]
    fig.legend(handles=legend, loc="lower center", ncol=len(legend), frameon=False, bbox_to_anchor=(.57, .035))

    for extension in ("pdf", "svg"):
        fig.savefig(HERE / f"dynamic_matched_phase_dispositions.{extension}")
    plt.close(fig)


if __name__ == "__main__":
    main()
