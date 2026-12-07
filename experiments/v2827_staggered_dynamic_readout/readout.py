"""Join the sealed experiment ledgers and compare the saved ablation tapes."""
import hashlib
import json
import os
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
ORIGINAL = RUNS / "v2824_north_offset_dynamic_pair"
RECOVERY = RUNS / "v2825_staggered_positive_audit_recovery"
CONTINUED = RUNS / "v2826_staggered_dynamic_unused_slots"
PHASES = ("positive", "negative")
METHODS = ("RP-CCR", "RP-CCR-AXIS", "RPP", "DWA", "MPPI")
TAPE_FILES = ("INITIAL_STATE.npz", "NATIVE_TRACE.npz", "CONTACTS.json.gz", "SENSORS.json.gz")


def read(path):
    return json.loads(path.read_bytes())


def figure(arms, path):
    import matplotlib.pyplot as plt

    labels = ("RP-CCR", "RP-CCR (axis only)", "RPP", "DWA", "MPPI")
    style = {"strict_arrival": ("o", "#10675F"), "safety_refusal": ("s", "#925023"),
             "other_nonarrival": ("D", "#4D657A")}
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "svg.fonttype": "none"})
    limit = max([8., *(row["terminal_distance_m"] for row in arms.values() if "terminal_distance_m" in row)])
    fig, axes = plt.subplots(1, 2, figsize=(8, 2.65), sharex=True, sharey=True, layout="constrained")
    for index, (phase, axis) in enumerate(zip(PHASES, axes, strict=True)):
        axis.axvline(.45, color="#777D82", linewidth=.8, linestyle="--")
        for position, method in enumerate(METHODS):
            row = arms[f"{phase}-{method.lower()}"]
            outcome = row["classification"]
            if outcome in style:
                marker, color = style[outcome]
                distance = row["terminal_distance_m"]
                axis.hlines(position, 0, distance, color=color, alpha=.6)
                axis.plot(distance, position, marker, color=color, markersize=4.5)
            else:
                axis.text(.65, position, outcome.replace("_", " "), va="center", color="#555D64")
        axis.set(yticks=range(5), yticklabels=labels, ylim=(4.55, -.55),
                 xlim=(-.12, limit + .25), xlabel="Stopped distance from goal (m)")
        axis.set_title(f"({'ab'[index]}) {phase.title()} actor phase", loc="left")
        axis.spines[["top", "right", "left"]].set_visible(False)
        axis.tick_params(axis="y", length=0)
    fig.savefig(path, metadata={"Date": None})
    plt.close(fig)


def join(original, continued, order):
    positive = "positive-rp-ccr"
    initial = original["arms"]
    unused = continued["continued_slots"]
    recovered = continued["read_only_positive_rp_ccr"]
    assert len(order) == len(set(order)) == continued["original_assignment_count"] == 10
    assert initial[positive] == continued["original_positive_rp_ccr"]
    assert initial[positive]["classification"] == recovered["original_classification"] == "technical_censor"
    assert recovered["classification"] == "safety_refusal"
    assert set(unused) == {key for key, row in initial.items() if row["classification"] == "unexecuted"}
    assert original["new_formal_assignments"] == continued["new_formal_assignments"] == 0
    arms = {key: dict(recovered if key == positive else unused[key]) for key in order}
    for key, row in arms.items():
        assert (row["phase"], row["method"]) == (initial[key]["phase"], initial[key]["method"])
    return arms


def main():
    assert os.sched_getaffinity(0) == {6}
    sys.path.insert(0, str(EXP / "v2735_dynamic_layout_transfer_readout"))
    import render
    from dispatch import VALID, contrasts, counts, load

    comparison = load(EXP / "v2751_supplemental_matched_bound_readout/screen.py")
    for name, digest in read(OUT / "INPUT_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name

    original = read(ORIGINAL / "SUMMARY/drive/RESULT.json")
    continued = read(CONTINUED / "SUMMARY/drive/RESULT.json")
    order = read(ORIGINAL / "ASSIGNMENTS.json")["order"]
    arms = join(original, continued, order)
    positive = "positive-rp-ccr"
    tapes = {}
    for key, row in arms.items():
        if row["classification"] not in VALID:
            continue
        drive = (ORIGINAL if key == positive else CONTINUED) / key / "drive"
        causal = RECOVERY / "drive" if key == positive else drive
        replay = read(drive / "REPLAY.json")
        physical = read(drive / "INDEPENDENT_AUDIT.json")
        trajectory = read(causal / "TRAJECTORY_AUDIT.json")
        assert replay["passed"] and physical["passed"] and trajectory["passed"]
        assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0
        assert row["physical_steps"] == replay["replay_native"] == physical["actual_native"]
        assert row["stop_native"] == trajectory["complete_stop_native"] == 2200
        assert trajectory["matched_prefix_native"] == 2200
        assert physical["bad_contacts"] == 0 and physical["minimum_clearance_m"] >= .15
        for field in ("maximum_actor_coverage_gap_m", "maximum_actuator_error"):
            assert trajectory[field] == 0
        row["solver_calls"] = physical["solver_calls"]
        row["minimum_clearance_m"] = physical["minimum_clearance_m"]
        row["minimum_causal_reserve_m"] = trajectory["minimum_physical_reserve_m"]
        row["lidar_packets"] = trajectory["verified_sensor_packets"]
        tapes[key] = drive

    paired = contrasts(arms, PHASES)
    mechanism = {}
    for phase in PHASES:
        if paired[phase]["ablation_available"]:
            left, right = (tapes[f"{phase}-{method}"] for method in ("rp-ccr", "rp-ccr-axis"))
            mechanism[phase] = comparison.compare(render, left, right)
            witness = render.mechanism(left, right)
            for field in ("matched_admission_witness", "proposal_calls", "expansions"):
                mechanism[phase][field] = witness[field]
    four_methods = {key: row for key, row in arms.items() if not key.endswith("-axis")}
    assert len(four_methods) == 8
    comparisons = {}
    for baseline in ("rpp", "dwa", "mppi"):
        outcomes = {}
        for phase in PHASES:
            full, other = (arms[f"{phase}-{method}"]["classification"] for method in ("rp-ccr", baseline))
            outcomes[phase] = (int(full == "strict_arrival") - int(other == "strict_arrival")
                               if full in VALID and other in VALID else None)
        comparisons[baseline.upper()] = outcomes
    output = OUT / "drive"
    output.mkdir()
    data = {"original_arms": original["arms"], "arms": arms, "counts": counts(arms),
            "four_method_counts": counts(four_methods), "paired": paired,
            "arrival_contrasts": comparisons, "mechanism": mechanism,
            "new_vehicle_steps": 0, "new_solver_calls": 0, "new_replay_steps": 0,
            "new_formal_assignments": 0}
    (output / "RESULT.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    figure(arms, output / "NORTH_STAGGERED_DYNAMIC.svg")


if __name__ == "__main__":
    main()
