"""Plot the observed departures, distinguishing certificate bounds from outcomes."""
import hashlib
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams.update({"svg.hashsalt": "phase-v2597", "font.size": 8})
from matplotlib import pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
OUT = RUNS / Path(__file__).resolve().parent.name
AXIS = RUNS / "v2596_vertical_axis_envelope_physical"
CERTIFICATES = RUNS / "v2595_vertical_causal_envelope_ablation/drive/RESULT.json"
PAIRS = {
    "east": ("v2593_vertical_reserved_east_commitment_pair/long", "v2593_vertical_reserved_east_commitment_pair/short"),
    "west": ("v2585_vertical_reserved_west_actual_terminal_extension/long",
             "v2586_vertical_reserved_west_terminal_matched_short/short"),
}
COLORS = ("#186758", "#9b5724", "#5b6595")


def read(path):
    return json.loads(path.read_bytes())


def measured(drive, goal):
    result = read(drive / "RESULT.json")
    assert result["passed"] and result["bad_contacts"] == 0 and result["stop_native"] == 2200
    assert all(read(drive / (name + ".json"))["passed"]
               for name in ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"))
    with np.load(drive / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as tape:
        distance = float(np.linalg.norm(tape["qpos"][-1, :2] - goal))
        assert abs(distance - result["terminal_distance_m"]) <= 1e-10
        assert len(tape["qpos"]) == result["physical_steps"]
    return {name: result[name] for name in (
        "classification", "terminal_distance_m", "physical_steps", "matched_late_prefix_native", "minimum_clearance_m")}


def main():
    assert os.sched_getaffinity(0) == {4}
    assert (AXIS / "QUEUE_EXIT").read_text().strip() == "0"
    summary = read(AXIS / "SUMMARY/drive/RESULT.json")
    assert summary["new_formal_outcomes"] == 0
    evidence = read(CERTIFICATES)
    assert evidence["passed"] and evidence["new_physical_steps"] == 0
    rows = {}
    for phase, pair in PAIRS.items():
        goal = read(RUNS / "v2549_vertical_full_stop_reference" / f"horizontal_{phase}_limit/TASK.json")["goal_xy"]
        axis_drive = AXIS / phase / "drive"
        long, short, axis = [measured(drive, goal) for drive in (*(RUNS / path / "drive" for path in pair), axis_drive)]
        assert [item["classification"] for item in (long, short, axis)] == [
            "strict_arrival", "safety_refusal", "safety_refusal"]
        root = evidence["phases"][phase]["departure_native"]
        assert all(item["matched_late_prefix_native"] == root for item in (long, short, axis))
        envelopes = evidence["phases"][phase]["blocks"][0]["envelopes"]
        assert all(item["actor_coverage_gap_m"] == 0 for item in envelopes.values())
        decision = read(axis_drive / "DECISION.json")
        assert decision["original_screen_exact"] and decision["executed_authority"] == "axis_cells"
        assert decision["axis_motion_and_brake"] == envelopes["axis_cells"]["motion_and_brake"]
        rows[phase] = {"departure_native": root, "motion_and_brake_lower_m": {
            key: value["motion_and_brake"]["actor_lower_m"] for key, value in envelopes.items()},
            "outcomes": {"periodic_long": long, "periodic_short": short, "axis_long": axis}}

    figure, axes = plt.subplots(1, 2, figsize=(7.8, 3.45), layout="constrained")
    offsets = np.asarray([-.24, 0., .24])
    phase_positions = np.arange(2)
    specs = (
        ("motion_and_brake_lower_m", ("periodic_history", "axis_cells", "public_strip"),
         ("Periodic history", "Axis cells", "Public strip"),
         "First motion block + full brake", "Predicted actor clearance bound (m)", .24353421020226934),
        ("outcomes", ("periodic_long", "axis_long", "periodic_short"),
         ("Periodic, long", "Axis cells, long", "Periodic, five-step"),
         "End of physical execution", "Measured distance to goal (m)", .45),
    )
    for ax, (field, keys, labels, title, ylabel, limit) in zip(axes, specs, strict=True):
        for offset, key, label, color in zip(offsets, keys, labels, COLORS, strict=True):
            values = [row[field][key] for row in rows.values()]
            if field == "outcomes":
                values = [item["terminal_distance_m"] for item in values]
            ax.bar(phase_positions + offset, values, width=.2, label=label, color=color, zorder=3)
        ax.axhline(limit, color="#353a45", ls="--", lw=1, zorder=4)
        ax.set(title=title, ylabel=ylabel, xticks=phase_positions, xticklabels=("East phase", "West phase"))
        ax.grid(axis="y", color="#e2e5e8", linewidth=.65)
        ax.spines[["right", "top"]].set_visible(False)
        ax.legend(loc="lower center", bbox_to_anchor=(.5, -.25), ncol=3, frameon=False, fontsize=7,
                  handlelength=1.2, columnspacing=.8)
    directory = OUT / "drive"
    directory.mkdir()
    svg = directory / "RESERVED_ROUTE_AXIS_ABLATION.svg"
    png = directory / "RESERVED_ROUTE_AXIS_ABLATION.png"
    figure.savefig(svg, metadata={"Date": None})
    figure.savefig(png, dpi=240)
    output = {"passed": True, "phases": rows, "new_physical_steps": 0, "new_formal_outcomes": 0,
              "figures": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (svg, png)}}
    (directory / "RESULT.json").write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
