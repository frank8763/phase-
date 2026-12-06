"""Plot the matched intermediate-cap admission and final endpoints."""
import gzip
import hashlib
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2724_north_mid_restored_figure"
TICK, CANDIDATE, BRAKE = 4300, 400, 2200
THRESHOLD = .24353421020226934


def rows(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def decision(drive):
    decisions = [r for r in rows(drive / "DECISIONS.jsonl") if r.get("native") == TICK]
    candidate, = [r for r in decisions if r["kind"] == "candidate" and r["motion_native"] == CANDIDATE]
    selected, = [r for r in decisions if r["kind"] == "motion"]
    reply, = [r for r in rows(drive / "NATIVE_REPLIES.jsonl") if r["native"] == TICK]
    profile = {key: value for key, value in reply["response"]["profile"].items() if key != "elapsed_s"}
    return candidate, selected, (reply["observation_sha256"], profile)


def compare_tapes(left, right, prefix=None):
    paths = [left / "vehicle", right / "vehicle"]
    with np.load(paths[0] / "NATIVE_TRACE.npz", allow_pickle=False) as a, np.load(
        paths[1] / "NATIVE_TRACE.npz", allow_pickle=False,
    ) as b:
        assert set(a.files) == set(b.files)
        end = len(a["ctrl"]) if prefix is None else prefix
        for key in a.files:
            lhs, rhs = (a[key], b[key]) if prefix is None else (a[key][:end], b[key][:end])
            assert np.array_equal(lhs, rhs), key
        n = min(len(a["ctrl"]), len(b["ctrl"]))
        differences = np.flatnonzero(np.any(a["ctrl"][:n] != b["ctrl"][:n], axis=1))
    for name, end_count in (("CONTACTS.json.gz", end + 1), ("SENSORS.json.gz", end // 5 + 1)):
        a, b = [json.loads(gzip.decompress((path / name).read_bytes())) for path in paths]
        if prefix is None:
            assert a == b, name
        else:
            assert a[:end_count] == b[:end_count], name
    first = int(differences[0] + 1) if len(differences) else None
    return first, end


def main():
    assert os.sched_getaffinity(0) == {4}
    binding = json.loads((OUT / "INPUTS.json").read_bytes())
    for path, digest in binding["sha256"].items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, path
    east_full, east_axis, west_full, west_axis = [ROOT / path for path in binding["drives"]]
    first, _ = compare_tapes(east_full, east_axis, TICK)
    west_difference, west_steps = compare_tapes(west_full, west_axis)
    assert first == 4501 and west_difference is None and west_steps == 6825
    full, axis = map(decision, (east_full, east_axis))
    assert full[2] == axis[2]
    assert full[0]["requests_sha256"] == axis[0]["requests_sha256"]
    for key in ("static_lower_m", "pose_sha256", "controls_sha256"):
        assert full[0]["proof"][key] == axis[0]["proof"][key], key
    values = [case[0]["proof"]["actor_lower_m"] for case in (full, axis)]
    assert values[0] >= THRESHOLD > values[1]
    assert full[0]["proof"]["admitted"] and not axis[0]["proof"]["admitted"]
    selected = [case[1]["motion_native"] for case in (full, axis)]
    assert selected == [400, 160]
    arms = {}
    for phase, name, drive in (("east", "full", east_full), ("east", "axis", east_axis),
                               ("west", "full", west_full), ("west", "axis", west_axis)):
        result = json.loads((drive / "RESULT.json").read_bytes())
        replies = rows(drive / "NATIVE_REPLIES.jsonl")
        assert len(replies) == result["solver_calls"]
        assert result["stop_native"] == BRAKE and result["passed"]
        fields = ("classification", "terminal_distance_m", "terminal_heading_error_rad", "solver_calls")
        arms.setdefault(phase, {})[name] = {key: result[key] for key in fields}
        arms[phase][name]["expansions"] = sum(r["response"]["profile"]["expanded"] for r in replies)
    assert arms["east"]["full"]["classification"] == "strict_arrival"
    assert all(row["classification"] == "safety_refusal" for row in
               (arms["east"]["axis"], *arms["west"].values()))
    drive = OUT / "drive"
    drive.mkdir()
    result = {
        "matched_east_tick": TICK, "first_east_control_difference_native": first,
        "same_east_proposal_and_west_trace": True, "matched_west_native_steps": west_steps,
        "candidate_motion_native": CANDIDATE, "brake_native": BRAKE, "prediction_threshold_m": THRESHOLD,
        "east_actor_clearance_lower_m": values, "east_selected_motion_native": selected,
        "arms": arms, "new_physical_steps": 0,
    }
    (drive / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")

    fig, axes = plt.subplots(1, 2, figsize=(8.2, 2.95), layout="constrained")
    names = ("Periodic history", "Axis cells")
    colors = ("#14686F", "#89623F")
    axes[0].barh(names, values, height=.5, color=colors)
    axes[0].axvline(THRESHOLD, color="#263238", linestyle="--", linewidth=1)
    for i, (value, count) in enumerate(zip(values, selected, strict=True)):
        axes[0].text(value + .006, i, f"{value:.3f} m", va="center", fontsize=8)
        axes[0].text(.006, i, f"{count} steps selected", va="center", color="white", fontsize=8)
    axes[0].invert_yaxis()
    axes[0].set(xlim=(0., .33), xlabel="Actor clearance lower bound (m)")
    axes[0].set_title("East: matched 400-step candidate", loc="left", fontsize=10)
    for i, (name, color) in enumerate(zip(("full", "axis"), colors, strict=True)):
        positions = np.arange(2) + (-.15 if i == 0 else .15)
        distances = [arms[phase][name]["terminal_distance_m"] for phase in ("east", "west")]
        bars = axes[1].barh(positions, distances, height=.27, color=color)
        axes[1].bar_label(bars, fmt="%.2f", padding=3, fontsize=7)
    axes[1].axvline(.45, color="#263238", linestyle="--", linewidth=1)
    axes[1].set(yticks=[0, 1], yticklabels=["East phase", "West phase"], xlim=(0., 6.9),
                xlabel="Stopped distance from goal (m)")
    axes[1].invert_yaxis()
    axes[1].set_title("Audited paired terminal distances", loc="left", fontsize=10)
    for axis in axes:
        axis.spines[["top", "right", "left"]].set_visible(False)
        axis.tick_params(axis="y", length=0)
    fig.savefig(drive / "NORTH_MID_ABLATION.svg", metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    main()
