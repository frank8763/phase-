"""Read physical evidence and isolate the first dynamic-policy divergence."""
import argparse
import gzip
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
TASK = "visible_crossing_B"
ABLATION = "AXIS-ABLATION"
MEMORY = "RP-CCR-AXIS"
ORIGINAL = "v2331_dynamic_axis_ablation"
RECOVERY = "v2335_dynamic_axis_audit_recovery"
ALTERNATE = "v2332_dynamic_alternate_phase"


def read(path):
    return json.loads(path.read_text()) if path.is_file() else None


def scope(batch, method):
    return RUNS / batch / TASK / method / "drive"


def archive(tag):
    receipt = read(RUNS / (tag + "-20261206-transport") / "REMOTE_CLOSURE.json")
    if receipt:
        assert all(receipt[key] for key in (
            "verified_blocks", "verified_members", "archive_sha256", "index_sha256", "git_readback"))
        return {key: receipt[key] for key in ("release", "release_id", "archive_sha256", "index_sha256",
                                               "verified_blocks", "verified_members", "reclaimed_allocated_bytes")}


def collect(batch, method, tag):
    path = scope(batch, method)
    terminal = read(path / "RESULT.json")
    historical_failure = read(path / "FAILURE.json")
    actual = read(path / "CAPABILITY_SUMMARY.json")
    replay = read(path / "REPLAY.json")
    independent = read(path / "INDEPENDENT_AUDIT.json")
    audit = read(path / ("ACTOR_AUDIT.json" if method == "REFERENCE" else "TRAJECTORY_AUDIT.json"))
    recovered = batch == ORIGINAL and method == ABLATION
    receipt = archive(tag)
    if recovered:
        terminal = read(RUNS / RECOVERY / "AXIS-ABLATION_RECOVERED_OUTCOME.json")
        audit = read(RUNS / RECOVERY / "AXIS-ABLATION_CAUSAL_AUDIT.json")
    ready = terminal and replay and independent and audit and receipt
    qualified = bool(ready and replay["passed"] and independent["passed"] and audit["passed"])
    if qualified:
        assert terminal["stop_native"] == 2200
        assert replay["replay_native"] == terminal["normal_native"] + 2200
        arrival = terminal["development_pose_arrival"]
        stopped_on_certificate = terminal.get("termination") == "RESERVED_STOP_EXHAUSTED"
        if recovered:
            last = list(decisions(path).values())[-1]
            stop_start = last["recovery_origin_after"]
            stopped_on_certificate = (stop_start is not None and last["selected"] == "RESERVED_BRAKE"
                                      and last["native_tick"] + last["applied_native"] == stop_start + 2200)
        status = "arrived" if arrival else "safety_refusal" if stopped_on_certificate else "nonarrival"
    elif historical_failure and not recovered:
        status = "technical_censor"
    elif terminal or historical_failure:
        status = "pending_verification"
    else:
        status = "in_progress" if path.is_dir() else "unexecuted"
    return {"method": method, "classification": status, "verified": qualified, "recorded": actual,
            "terminal": terminal, "original_failure": historical_failure, "recovered_on_original_record": recovered,
            "replay": replay, "physical_audit": independent, "causal_or_actor_audit": audit, "archive": receipt}


def packets(path):
    with gzip.open(path / "vehicle/SENSORS.json.gz", "rt") as stream:
        return json.load(stream)


def decisions(path):
    with (path / "CAUSAL_DECISIONS.jsonl").open() as stream:
        return {row["native_tick"]: row for row in map(json.loads, stream)}


def initial_state_equal(paths):
    with np.load(paths[0] / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as a, np.load(
        paths[1] / "vehicle/INITIAL_STATE.npz", allow_pickle=False,
    ) as b:
        return set(a.files) == set(b.files) and all(np.array_equal(a[key], b[key]) for key in a.files)


def first_difference(left, right):
    return next((i for i, (a, b) in enumerate(zip(left, right)) if a != b), None)


def compare(paths, rows):
    a, b = rows
    scans = [packets(path) for path in paths]
    setup = [read(path / "vehicle/SETUP.json") for path in paths]
    commands = [[row[1:] for row in read(path / "vehicle/BODY_COMMANDS.json")] for path in paths]
    # Field zero is a wall-clock measurement. The row index is the native tick.
    first = first_difference(commands[0], commands[1])
    logs = [decisions(path) for path in paths]
    common = sorted(logs[0].keys() & logs[1].keys())
    first_forecast = next((tick for tick in common if logs[0][tick]["forecast"] != logs[1][tick]["forecast"]), None)
    first_commitment = next((tick for tick in common if any(
        logs[0][tick][key] != logs[1][tick][key] for key in ("selected", "applied_native"))), None)
    stops = [max(0, len(log) - 2200) for log in commands]
    pair = {"same_model": setup[0]["model_sha256"] == setup[1]["model_sha256"],
            "same_actor": setup[0]["actor"] == setup[1]["actor"],
            "same_full_initial_state": initial_state_equal(paths), "same_first_scan": scans[0][0] == scans[1][0]}
    assert all(pair.values()), pair
    if first is not None:
        prefix_scans = [[row for row in stream if row["native_tick"] <= first] for stream in scans]
        with np.load(paths[0] / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as a_trace, np.load(
            paths[1] / "vehicle/NATIVE_TRACE.npz", allow_pickle=False,
        ) as b_trace:
            physical_prefix = all(np.array_equal(a_trace[key][:first], b_trace[key][:first])
                                  for key in ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat"))
        event = {"native_tick": first, "identical_sensor_history": prefix_scans[0] == prefix_scans[1],
                 "identical_native_prefix": physical_prefix, "commands": [log[first] for log in commands],
                 "covering_decisions": [log[max(tick for tick in log if tick <= first)] for log in logs]}
    else:
        event = None
    if first_commitment is not None and (first is None or first_commitment <= first):
        commitment = [log[first_commitment] for log in logs]
        assert commitment[0]["origin"] == commitment[1]["origin"]
    else:
        commitment = None
    final_brake = [{"entry": log.get(stop), "last_observation": log[max(log)]}
                   for log, stop in zip(logs, stops)]
    return {"pairing": pair, "first_common_forecast_difference_tick": first_forecast,
            "first_shared_origin_commitment_difference": commitment, "first_command_difference": event,
            "common_command_overlap_ticks": min(map(len, commands)), "terminal_brake_evidence": final_brake,
            "forward_ticks": [sum(row[0] > 0 for row in log[:stop]) for log, stop in zip(commands, stops)],
            "terminal_distance_memory_minus_ablation_m": b["terminal"]["goal_distance_m"] - a["terminal"]["goal_distance_m"],
            "resumptions_memory_minus_ablation": len(b["causal_or_actor_audit"]["successful_resumptions"])
            - len(a["causal_or_actor_audit"]["successful_resumptions"]),
            "arrivals": [row["terminal"]["development_pose_arrival"] for row in rows]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    assert os.sched_getaffinity(0) == {4}
    batches = (
        ("pi_over_2", ORIGINAL, RECOVERY, "phase-v2331-visible-b-axis-ablation", "phase-v2335-visible-b-rp-ccr-axis"),
        ("three_pi_over_2", ALTERNATE, ALTERNATE, "phase-v2332-visible-b-alt-axis-ablation", "phase-v2332-visible-b-alt-rp-ccr-axis"),
    )
    report = {"new_physical_steps": 0, "formal_assignments": 0, "pairs": {}}
    for phase, left, right, left_tag, right_tag in batches:
        rows = [collect(left, ABLATION, left_tag), collect(right, MEMORY, right_tag)]
        paired = compare((scope(left, ABLATION), scope(right, MEMORY)), rows) if all(row["verified"] for row in rows) else None
        reference = collect(ALTERNATE, "REFERENCE", "phase-v2332-visible-b-alt-reference") if right == ALTERNATE else None
        report["pairs"][phase] = {"reference": reference, "arms": rows, "paired": paired}
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
