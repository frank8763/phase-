"""Verify archival phase pairs and render their stopped goal distances."""
import gzip
import hashlib
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from dispatch import OUT, PHASES, ROOT, contrasts, counts


VALID = {"strict_arrival", "safety_refusal", "other_nonarrival"}
METHODS = ("rp-ccr", "rp-ccr-axis", "rpp", "dwa", "mppi")
LABELS = ("RP-CCR", "Axis only", "RPP", "DWA", "MPPI")
SCOPES = (("north", "North layout", ("east", "west")), ("east", "East layout", ("positive", "negative")))


def json_lines(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def common_tape(left, right):
    vehicle = [drive / "vehicle" for drive in (left, right)]
    with np.load(vehicle[0] / "INITIAL_STATE.npz", allow_pickle=False) as a, np.load(
        vehicle[1] / "INITIAL_STATE.npz", allow_pickle=False
    ) as b:
        assert np.array_equal(a["state"], b["state"])
    with np.load(vehicle[0] / "NATIVE_TRACE.npz", allow_pickle=False) as a, np.load(
        vehicle[1] / "NATIVE_TRACE.npz", allow_pickle=False
    ) as b:
        assert set(a.files) == set(b.files)
        lengths = [len(a["ctrl"]), len(b["ctrl"])]
        n = min(lengths)
        equal = np.ones(n, dtype=bool)
        for field in a.files:
            equal &= np.all((a[field][:n] == b[field][:n]).reshape(n, -1), axis=1)
        different = np.flatnonzero(~equal)
        common = int(different[0]) if len(different) else n
        control = np.flatnonzero(np.any(a["ctrl"][:n] != b["ctrl"][:n], axis=1))
    for name, count in (("CONTACTS.json.gz", common + 1), ("SENSORS.json.gz", common // 5 + 1)):
        a, b = [json.loads(gzip.decompress((folder / name).read_bytes())) for folder in vehicle]
        assert a[:count] == b[:count], name
    assert common >= 2200
    return {"exact_common_native": common, "lengths_native": lengths,
            "first_realized_control_difference_native": int(control[0] + 1) if len(control) else None,
            "tapes_identical": lengths[0] == lengths[1] == common}


def mechanism(left, right):
    result = common_tape(left, right)
    cutoff = result["exact_common_native"]
    decisions = [json_lines(drive / "DECISIONS.jsonl") for drive in (left, right)]
    replies = [{(row["native"], row["attempt"]): row for row in json_lines(drive / "NATIVE_REPLIES.jsonl")}
               for drive in (left, right)]
    candidates = [{(row["native"], row["attempt"], row["motion_native"]): row for row in trail
                   if row["kind"] == "candidate" and row["native"] <= cutoff} for trail in decisions]
    selected = [{row["native"]: row["motion_native"] for row in trail if row["kind"] == "motion"} for trail in decisions]
    witness = None
    for key in sorted(candidates[0].keys() & candidates[1].keys(), key=lambda row: (row[0], row[1], -row[2])):
        a, b = (rows[key] for rows in candidates)
        if a["proof"]["admitted"] == b["proof"]["admitted"]:
            continue
        canonical = []
        for rows in replies:
            reply = rows[key[:2]]
            profile = {name: value for name, value in reply["response"]["profile"].items() if name != "elapsed_s"}
            canonical.append((reply["route_index"], reply["observation_sha256"], profile))
        if canonical[0] != canonical[1] or a["requests_sha256"] != b["requests_sha256"]:
            continue
        if any(a["proof"][name] != b["proof"][name] for name in ("pose_sha256", "controls_sha256", "static_lower_m", "legal")):
            continue
        witness = {"native": key[0], "candidate_motion_native": key[2],
                   "actor_lower_m": [row["proof"]["actor_lower_m"] for row in (a, b)],
                   "admitted": [row["proof"]["admitted"] for row in (a, b)],
                   "selected_motion_native": [rows.get(key[0], 0) for rows in selected]}
        break
    result["matched_admission_witness"] = witness
    result["proposal_calls"] = [len(rows) for rows in replies]
    result["expansions"] = [sum(row["response"]["profile"]["expanded"] for row in rows.values()) for rows in replies]
    return result


def figure(arms, output):
    plt.rcParams.update({"font.size": 8, "svg.fonttype": "none"})
    fig, axes = plt.subplots(2, 2, figsize=(8.1, 4.8), sharex=True, layout="constrained")
    marker = {"strict_arrival": "o", "safety_refusal": "s", "other_nonarrival": "D"}
    color = {"strict_arrival": "#126961", "safety_refusal": "#8B5B32", "other_nonarrival": "#4B6073"}
    for line, (key, title, phases) in enumerate(SCOPES):
        for column, phase in enumerate(phases):
            ax = axes[line, column]
            ax.axvline(.45, color="#6B7275", linewidth=.8, linestyle="--")
            for position, method in enumerate(METHODS):
                row = arms[key][f"{phase}-{method}"]
                event = row["classification"]
                if event in VALID:
                    distance = row["terminal_distance_m"]
                    ax.hlines(position, 0, distance, color=color[event], linewidth=1.2, alpha=.7)
                    ax.scatter(distance, position, marker=marker[event], color=color[event], s=18, zorder=3)
                else:
                    ax.text(.6, position, event.replace("_", " "), va="center", color="#626A70")
            ax.set(yticks=range(5), yticklabels=LABELS if column == 0 else [], ylim=(4.5, -.5), xlim=(-.04, 8.5))
            ax.set_title(f"{title}, {phase} phase", loc="left", fontsize=9)
            ax.spines[["top", "right", "left"]].set_visible(False)
            ax.tick_params(axis="y", length=0)
            if line == 1:
                ax.set_xlabel("Stopped distance from goal (m)")
    fig.savefig(output, metadata={"Date": None})
    plt.close(fig)


def main():
    assert os.sched_getaffinity(0) == {4}
    binding = json.loads((OUT / "INPUTS.json").read_bytes())
    for name, sha in binding["sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
    arms = binding["arms"]
    pairs = {}
    for phase in ("positive", "negative"):
        labels = [f"{phase}-{suffix}" for suffix in ("rp-ccr", "rp-ccr-axis")]
        if all(arms["east"][label]["classification"] in VALID for label in labels):
            pairs[phase] = mechanism(*(ROOT / binding["east_drives"][label] for label in labels))
        else:
            pairs[phase] = None
    drive = OUT / "drive"
    drive.mkdir()
    result = {"arms": arms, "east_mechanism": pairs, "new_physical_steps": 0,
              "counts": {key: counts(rows) for key, rows in arms.items()},
              "paired": {key: contrasts(rows, PHASES[key]) for key, rows in arms.items()},
              "comparison_layouts": 2, "overall_superiority_supported": False}
    (drive / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    figure(arms, drive / "DYNAMIC_LAYOUT_TRANSFER.svg")


if __name__ == "__main__":
    main()
