"""Render the first matched A and B observations with clear value labels."""
import os


def render(root, out, data):
    os.environ["MPLCONFIGDIR"] = str(out / "cache")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {"arrival": "#166A67", "safety_refusal": "#98452F", "other_nonarrival": "#596A7D"}
    panels = (("B · Forecast and duration ablation", data["B"],
               ("Broad fixed", "Dense fixed", "Dense goal-aware"), ("Broad fixed", "Dense fixed", "Dense goal-aware")),
              ("A · Prospective observation contrast", data["A"],
               ("stationary", "active"), ("Stationary initial observation", "Active initial observation")))
    style = {"font.size": 10.5, "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True}
    with plt.rc_context(style):
        fig, axes = plt.subplots(2, 1, figsize=(8.4, 5.5), sharex=True, layout="constrained")
        for ax, (title, group, names, labels) in zip(axes, panels, strict=True):
            y = list(reversed(range(len(names))))
            for position, name in zip(y, names, strict=True):
                row = group[name]
                value = row["terminal_distance_m"]
                ax.barh(position, value, height=.47, color=colors[row["classification"]])
                inset = value < .45
                ax.text(value-.025 if inset else value+.043, position, f"{value:.3f}",
                        ha="right" if inset else "left", va="center", color="white" if inset else "#253846")
            ax.axvline(.45, color="#53657A", linestyle="--", linewidth=1.1)
            ax.set(yticks=y, yticklabels=labels, xlim=(0, 3), ylim=(-.55, y[0]+.62))
            ax.set_title(title, loc="left", fontsize=12, fontweight="bold", pad=8)
            ax.grid(axis="x", color="#E5EAEE")
        axes[1].set_xlabel("Measured terminal distance to goal (m)   ·   dashed line marks the arrival range limit")
        path = root / "docs/figures/phase_matched_ablation_and_a_navigation_v2_20261206.png"
        assert not path.exists()
        fig.savefig(path, dpi=240)
        plt.close(fig)
    return path
