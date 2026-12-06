"""Audit matched nominal and faster admissions in the saved Phase tapes."""
import hashlib
import json
import os
import sys

from dispatch import EXP, OUT, ROOT, load


KINDS = ("candidate", "speed_candidate")


def records(rows, fields):
    mapped = {tuple(row[name] for name in fields): row for row in rows}
    assert len(mapped) == len(rows), fields
    return mapped


def selected(row):
    return None if row is None else {
        "native": row["native"], "motion_native": row["motion_native"],
        "requests_sha256": row["requests_sha256"], "request_speed_m_s": row.get("request_speed_m_s", 0.08),
        "actor_lower_m": row["proof"]["actor_lower_m"],
    }


def compare(reference, matcher, left, right):
    tape = reference.common_tape(left, right)
    cutoff = tape["exact_common_native"]
    drives = (left, right)
    logs = [reference.json_lines(drive / "DECISIONS.jsonl") for drive in drives]
    replies = [records(reference.json_lines(drive / "NATIVE_REPLIES.jsonl"), ("native", "attempt")) for drive in drives]
    motions = [{row["native"]: row for row in trail if row["kind"] == "motion"} for trail in logs]
    counts = {}
    for kind in KINDS:
        candidates = [records([row for row in log if row["kind"] == kind and row["native"] <= cutoff],
                              ("native", "attempt", "motion_native")) for log in logs]
        shared_keys = candidates[0].keys() & candidates[1].keys()
        matched = []
        for key in sorted(shared_keys):
            a, b = (rows[key] for rows in candidates)
            if not matcher.bind_candidate(a, replies[0][key[:2]], b, replies[1][key[:2]]):
                continue
            if kind == "speed_candidate" and a["nominal_requests_sha256"] != b["nominal_requests_sha256"]:
                continue
            bounds = [row["proof"]["actor_lower_m"] for row in (a, b)]
            flags = [row["proof"]["admitted"] for row in (a, b)]
            assert all(row["proof"]["predicted_steps"] == key[2] + 2200 for row in (a, b))
            witness = {"native": key[0], "attempt": key[1], "motion_native": key[2],
                       "actor_lower_m": bounds, "full_minus_axis_m": bounds[0] - bounds[1], "admitted": flags}
            if flags[0] != flags[1]:
                assert [bound >= matcher.FLOOR for bound in bounds] == flags
                witness["request_sha256"] = a["requests_sha256"]
                witness["predicted_pose_sha256"] = a["proof"]["pose_sha256"]
                witness["predicted_control_sha256"] = a["proof"]["controls_sha256"]
                witness["observation_sha256"] = replies[0][key[:2]]["observation_sha256"]
                witness["selected_motion"] = [selected(arm.get(key[0])) for arm in motions]
            matched.append(witness)
        counts[kind] = {
            "matched": len(matched), "full_bound_higher": sum(w["full_minus_axis_m"] > matcher.ATOL for w in matched),
            "axis_bound_higher": sum(w["full_minus_axis_m"] < -matcher.ATOL for w in matched),
            "equal_bound": sum(abs(w["full_minus_axis_m"]) <= matcher.ATOL for w in matched),
            "full_only_keys": len(candidates[0].keys() - candidates[1].keys()),
            "axis_only_keys": len(candidates[1].keys() - candidates[0].keys()),
            "different_inputs_at_shared_key": len(shared_keys) - len(matched),
            "admission_changes": [w for w in matched if w["admitted"][0] != w["admitted"][1]],
            "total_evaluated": [sum(row["kind"] == kind for row in log) for log in logs],
        }
    for row in counts.values():
        assert row["matched"] == row["full_bound_higher"] + row["axis_bound_higher"] + row["equal_bound"]
    return {**tape, "proofs": counts, "native_calls": [len(arm) for arm in replies],
            "native_expansions": [sum(reply["response"]["profile"]["expanded"] for reply in arm.values()) for arm in replies]}


def prior_reference():
    folder = EXP / "v2735_dynamic_layout_transfer_readout"
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(folder / "dispatch.py")
        return load(folder / "render.py")
    finally:
        sys.modules["dispatch"] = previous


def main():
    assert os.sched_getaffinity(0) == {4}
    document = json.loads((OUT / "INPUTS.json").read_bytes())
    for name, expected in document["sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
    reference = prior_reference()
    matcher = load(EXP / "v2751_supplemental_matched_bound_readout/screen.py")
    measured = {}
    for layout, phases in document["pairs"].items():
        measured[layout] = {}
        for phase, pair in phases.items():
            row = {"classifications": pair["classifications"], "measurement": None}
            if pair["drives"]:
                row["measurement"] = compare(reference, matcher, *(ROOT / name for name in pair["drives"]))
            measured[layout][phase] = row
    assert sum(map(len, measured.values())) == 6
    drive = OUT / "drive"
    drive.mkdir()
    (drive / "RESULT.json").write_text(json.dumps({"layouts": measured, "new_physical_steps": 0, "new_solver_calls": 0},
                                                indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
