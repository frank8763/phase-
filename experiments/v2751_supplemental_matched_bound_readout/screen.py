"""Compare only matching native proposals inside the exact common tape."""
import hashlib
import json
import os

from dispatch import EXP, OUT, ROOT, load


FLOOR = .24353421020226934
ATOL = 1e-12
CHECKED = ("pose_sha256", "controls_sha256", "static_lower_m", "legal")


def profile(row):
    return {key: value for key, value in row["response"]["profile"].items() if key != "elapsed_s"}


def bind_candidate(row, reply, other_row, other_reply):
    return (row["requests_sha256"] == other_row["requests_sha256"]
            and reply["route_index"] == other_reply["route_index"]
            and reply["observation_sha256"] == other_reply["observation_sha256"]
            and profile(reply) == profile(other_reply)
            and all(row["proof"][key] == other_row["proof"][key] for key in CHECKED))


def compare(readout, left, right):
    common = readout.common_tape(left, right)
    cutoff = common["exact_common_native"]
    rows = [readout.json_lines(drive / "DECISIONS.jsonl") for drive in (left, right)]
    candidates = [{(row["native"], row["attempt"], row["motion_native"]): row for row in log
                   if row["kind"] == "candidate" and row["native"] <= cutoff} for log in rows]
    proposals = [{(row["native"], row["attempt"]): row for row in readout.json_lines(drive / "NATIVE_REPLIES.jsonl")}
                 for drive in (left, right)]
    common_keys = candidates[0].keys() & candidates[1].keys()
    scores = []
    for key in sorted(common_keys):
        a, b = (values[key] for values in candidates)
        left_reply, right_reply = (values[key[:2]] for values in proposals)
        if not bind_candidate(a, left_reply, b, right_reply):
            continue
        bounds = [row["proof"]["actor_lower_m"] for row in (a, b)]
        flags = [row["proof"]["admitted"] for row in (a, b)]
        if flags[0] != flags[1]:
            assert [value >= FLOOR for value in bounds] == flags
        scores.append({"native": key[0], "attempt": key[1], "motion_native": key[2], "actor_lower_m": bounds,
                       "full_minus_axis_m": bounds[0] - bounds[1], "admitted": flags})
    return {**common, "matched_candidates": len(scores), "same_key_input_differences": len(common_keys) - len(scores),
            "full_only_candidate_keys": len(candidates[0].keys() - candidates[1].keys()),
            "axis_only_candidate_keys": len(candidates[1].keys() - candidates[0].keys()),
            "full_bound_higher": sum(row["full_minus_axis_m"] > ATOL for row in scores),
            "axis_bound_higher": sum(row["full_minus_axis_m"] < -ATOL for row in scores),
            "actor_bound_equal": sum(abs(row["full_minus_axis_m"]) <= ATOL for row in scores),
            "maximum_full_minus_axis": max(scores, key=lambda row: row["full_minus_axis_m"], default=None),
            "minimum_full_minus_axis": min(scores, key=lambda row: row["full_minus_axis_m"], default=None),
            "different_admission": [row for row in scores if row["admitted"][0] != row["admitted"][1]]}


def main():
    assert os.sched_getaffinity(0) == {4}
    bound = json.loads((OUT / "INPUTS.json").read_bytes())
    for name, digest in bound["sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    reference = load(EXP / "v2735_dynamic_layout_transfer_readout/render.py", "phase_v2751_exact_prefix")
    results = {}
    for layout, by_arm in bound["drives"].items():
        results[layout] = {}
        for phase in ("positive", "negative"):
            labels = [f"{phase}-rp-ccr", f"{phase}-rp-ccr-axis"]
            contrast = bound["paired"][layout][phase]
            if contrast["ablation_available"]:
                measurement = compare(reference, *(ROOT / by_arm[label] for label in labels))
                assert measurement["matched_candidates"] == (
                    measurement["full_bound_higher"] + measurement["axis_bound_higher"] + measurement["actor_bound_equal"])
                measurement["strict_arrival_difference"] = contrast["arrival_difference"]
            else:
                measurement = None
            results[layout][phase] = measurement
    drive = OUT / "drive"
    drive.mkdir()
    (drive / "RESULT.json").write_text(json.dumps({"layouts": results, "new_physical_steps": 0, "new_solver_calls": 0},
                                                  indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
