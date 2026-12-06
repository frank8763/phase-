"""Plot the audited commitment-length intervention."""
import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    summary_path, decisions_path, figure_path = map(Path, sys.argv[1:])
    summary = json.loads(summary_path.read_bytes())
    short = summary["same_command_short"]
    long = summary["same_command_anchor"]
    proof = summary["qualification"]
    root = proof["long_commitment"]["native_tick"]
    floor = proof["long_commitment"]["floor_m"]
    dt = .01

    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(2, 1, figsize=(7.1, 5.3), layout="constrained")
    top, bottom = axes
    colours = {"prefix": "#7B8795", "forward": "#087E8B", "brake": "#D57646"}
    for ypos, row in enumerate((short, long)):
        normal = row["normal_native"]
        total = row["actual_native"]
        for start, end, color in (
            (0, root, colours["prefix"]), (root, normal, colours["forward"]),
            (normal, total, colours["brake"]),
        ):
            top.barh(ypos, (end-start)*dt, left=start*dt, color=color, height=.32)
        distance = row.get("terminal_distance_m", row.get("goal_distance_m"))
        top.text(total*dt + 1., ypos, f"{distance:.3f} m to goal", va="center", fontsize=9)
    top.set_yticks([0, 1], ["Five-step recertification", "Long commitment"])
    top.axvline(root*dt, linestyle=":", color="#172539")
    top.set_xlim(0, long["actual_native"]*dt + 21.)
    top.set_xlabel("Simulated time (s)")
    top.set_title("Same measured root and same forward command", loc="left")
    top.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=colours[key], label=label)
                        for key, label in (("prefix", "Common approach"), ("forward", "Forward"),
                                           ("brake", "Full brake"))],
               frameon=False, ncols=3, fontsize=8, loc="center right", bbox_to_anchor=(1., .5))

    rows = [row for line in decisions_path.read_text().splitlines()
            if (row := json.loads(line))["type"] in ("APPLY", "REFUSE")]
    offsets = [(row["native"]-root)*dt for row in rows]
    margin = [(row["certificate"]["actor_m"]-floor)*1000. for row in rows]
    bottom.axhline(0, linestyle="--", color="#64748B", linewidth=1, label="Original prediction floor")
    bottom.plot(offsets, margin, marker="o", markersize=4, color=colours["forward"],
                label="Five forward steps plus full brake")
    bottom.scatter(offsets[-1], margin[-1], s=55, color="#B63D32", zorder=5, label="First refusal")
    bottom.scatter(0., (proof["long_commitment"]["actor_m"]-floor)*1000., marker="D",
                   s=37, facecolors="white", edgecolors="#172539", zorder=4,
                   label="Long action plus full brake at root")
    bottom.set_title("Predicted actor clearance above the original floor", loc="left")
    bottom.set_xlabel("Simulated time from shared root (s)")
    bottom.set_ylabel("Clearance margin (mm)")
    bottom.legend(loc="best", frameon=False, fontsize=8)
    fig.savefig(figure_path, dpi=200)


if __name__ == "__main__":
    main()
