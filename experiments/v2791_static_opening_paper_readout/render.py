"""Plot audited final distances without imputing unavailable arms."""
import json
import os

import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from dispatch import METHODS, OUT, TITLES


MARKERS = {"strict_arrival": "o", "safety_refusal": "s", "other_nonarrival": "D"}
COLORS = ("#145a70", "#a65529", "#665588", "#2e755d")


def draw(data, path):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "svg.fonttype": "none"})
    fig, axes = plt.subplots(2, 2, figsize=(7.35, 4.65), sharex=True, sharey=True)
    width = max((row["terminal_distance_m"] for methods in data.values() for row in methods.values()
                 if row["classification"] in MARKERS), default=1.)
    for ax, (key, title) in zip(axes.flat, TITLES.items(), strict=True):
        ax.set_title(title, loc="left", fontweight="medium", pad=6)
        ax.axvline(.45, color="#667477", ls="--", lw=.9, zorder=1)
        for i, (method, color) in enumerate(zip(METHODS, COLORS, strict=True)):
            value = data[key][method]
            marker = MARKERS.get(value["classification"])
            if marker:
                ax.scatter(value["terminal_distance_m"], i, marker=marker, c=color, s=46, zorder=3)
            else:
                caption = "Technical censor" if value["classification"] == "technical_censor" else "Unexecuted"
                ax.text(.96, i, caption, ha="right", va="center", color="#5b686d", fontsize=8,
                        transform=ax.get_yaxis_transform())
        ax.set_yticks(range(len(METHODS)), labels=METHODS)
        ax.set_ylim(3.5, -.5)
        ax.set_xlim(0, max(1.2, width * 1.09))
        ax.set_axisbelow(True)
        ax.grid(axis="x", color="#dce3e4", lw=.7)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.tick_params(axis="y", length=0)
    fig.supxlabel("Stopped distance to goal (m)", y=.13)
    legend = [Line2D([], [], marker=m, ls="", color="#31474d", label=name) for m, name in
              (("o", "Strict arrival"), ("s", "Safety refusal"), ("D", "Bounded nonarrival"))]
    legend.append(Line2D([], [], ls="--", lw=.9, color="#667477", label="Goal distance limit"))
    fig.legend(handles=legend, loc="lower center", ncol=4, frameon=False, fontsize=8, bbox_to_anchor=(.5, .02))
    fig.subplots_adjust(left=.15, right=.98, top=.93, bottom=.22, wspace=.18, hspace=.42)
    fig.savefig(path, format="svg", metadata={"Date": None, "Title": "Static opening pairs at the 1,600-step limit"})
    plt.close(fig)


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {4}
    data = json.loads((OUT / "INPUTS.json").read_text())
    draw(data["shorter"], OUT / "drive/OFFSET_OPENINGS.svg")
