"""Plot archived north staggered references and the registered delay screen."""
from pathlib import Path
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
LAYOUT = "north_staggered_opening_negative_offset"
PHASES = ("positive_axis_limit", "negative_axis_limit")
PREDICTION_FLOOR = 0.24353421020226934
ARRIVAL_RADIUS = 0.45
PHASE_COLORS = ("#0072B2", "#B45309")
OUTPUT = ROOT / "docs/paper_ras/working_20261126/figures/north_staggered_references.svg"


def read(scope, path):
    return json.loads((RUNS / scope / path).read_text())


def reference(scope):
    return read(scope, "SUMMARY/drive/RESULT.json")


def verify(row, classification):
    assert row["classification"] == classification
    assert row["passed"] and row["stop_native"] == 2200
    assert row["bad_contacts"] == row["replay_error"] == 0
    assert row["minimum_clearance_m"] >= 0.15


def plot(figure_path):
    geometry = read("v2808_staggered_actor_geometry", "drive/RESULT.json")["cases"][LAYOUT]["all_delays"]
    static = reference("v2807_staggered_static_reference")["layouts"][LAYOUT]
    fixed = reference("v2812_staggered_moving_audit_recovery")["conditions"]
    shared = reference("v2813_staggered_common_delay_references")["conditions"]

    verify(static, "strict_arrival")
    markers = ("o", "s")
    phase_names = ("Positive phase", "Negative phase")
    scanned = []
    matplotlib.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "svg.hashsalt": "phase-north-staggered"})
    fig, (delay, outcomes) = plt.subplots(1, 2, figsize=(10.1, 3.35), layout="constrained")
    for phase, color, marker, name in zip(PHASES, PHASE_COLORS, markers, phase_names, strict=True):
        rows = geometry[phase]
        seconds = [row["delay_s"] for row in rows]
        assert seconds == list(range(97))
        lower = [row["lower_m"] for row in rows]
        scanned.append({second for second, bound in zip(seconds, lower, strict=True) if bound >= PREDICTION_FLOOR})
        delay.plot(seconds, lower, color=color, lw=1.6, label=name)
        delay.scatter([20, 68], [lower[20], lower[68]], color=color, marker=marker, s=23, zorder=4)
    assert scanned[0] & scanned[1] == {20, 68}
    delay.axhline(PREDICTION_FLOOR, color="#455A64", linestyle="--", linewidth=0.9, label="Screen floor")
    for second, style in [(22, ":"), (68, "-.")]:
        delay.axvline(second, color="#6B7280", linestyle=style, linewidth=0.9)
        delay.text(second + 1.2, -0.55, f"{second} s", color="#4B5563", va="bottom")
    delay.set(xlabel="Scheduled departure (s)", ylabel="Geometry lower bound (m)", xlim=(0, 96), ylim=(-0.58, 0.61))
    delay.set_title("(a) Registered geometry screen", loc="left", fontweight="bold")
    delay.legend(loc="upper center", ncols=3, fontsize=8, facecolor="white", edgecolor="none", framealpha=1)

    outcomes.scatter(static["terminal_distance_m"], 0, color="#374151", marker="D", s=31, zorder=4)
    for offset, phase, color, marker in zip((-0.095, 0.095), PHASES, PHASE_COLORS, markers, strict=True):
        key = f"{LAYOUT}_{phase}"
        for idx, collection in enumerate((fixed, shared), start=1):
            row = collection[key]
            verify(row, "safety_refusal")
            if collection is shared:
                assert row["requested_departure_native"] == 6800
            outcomes.scatter(row["terminal_distance_m"], idx + offset, color=color, marker=marker, s=32, zorder=4)
    outcomes.axvline(ARRIVAL_RADIUS, color="#455A64", linestyle="--", linewidth=0.9)
    outcomes.text(0.55, 0.47, "0.45 m position limit", color="#4B5563", va="center")
    outcomes.set(xlabel="Measured stopped distance to goal (m)", xlim=(0, 7), ylim=(2.45, -0.45),
                 yticks=[0, 1, 2], yticklabels=["Static", "Dynamic · 22 s", "Dynamic · 68 s"])
    outcomes.set_title("(b) Audited reference outcomes", loc="left", fontweight="bold")
    outcomes.grid(axis="y", color="#E5E7EB", linewidth=0.8)
    for axis in (delay, outcomes):
        axis.spines[["top", "right"]].set_visible(False)

    metadata = {"Date": None} if figure_path.suffix == ".svg" else None
    fig.savefig(figure_path, dpi=175, metadata=metadata)
    plt.close(fig)


if __name__ == "__main__":
    plot(Path(sys.argv[1]) if len(sys.argv) > 1 else OUTPUT)
