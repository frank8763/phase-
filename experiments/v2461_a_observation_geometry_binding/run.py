"""Cross the logged actor envelopes and predicted paths at measured roots."""
import gzip
import json
import os
import sys

import numpy as np

from dispatch import ARMS, CASE, CELLS, EXP, OUT, ROOT, load


def audit_roots(policy, fixture, evaluator, directory, checkpoints, scratch):
    drive = directory / CASE / "NAVIGATE/drive"
    files = drive / "vehicle"
    setup = policy.ref.read(files / "SETUP.json")
    task = policy.ref.read(directory / "CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    with gzip.open(files / "SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    commands = policy.ref.read(files / "BODY_COMMANDS.json")
    expected = [json.loads(row) for row in (drive / "ACTIVE_OBSERVATION.jsonl").read_text().splitlines()]
    decisions = {row["native"]: row["certificate"] for row in expected if row["action"] == "FINISH"}
    final = checkpoints[-1]
    captured = {}

    class LastRegisteredRoot(BaseException):
        pass

    refined = policy.refined_forecast

    def inspect(gate, task, history, stamp, current, settled):
        result = refined(gate, task, history, stamp, current, settled)
        native = packets[len(history)-1]["native_tick"]
        if native in checkpoints:
            proof, poses, lower, upper = result
            assert proof == decisions[native] and proof["dense_available"]
            captured[native] = (float(stamp), proof, poses, lower, upper, gate.footprint)
        if native == final:
            raise LastRegisteredRoot
        return result

    policy.dense.entry.OUT = directory
    policy.refined_forecast = inspect
    scratch.mkdir(parents=True)
    journal = scratch / "ACTIVE_OBSERVATION.jsonl"
    try:
        with np.load(files / "NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
            files / "INITIAL_STATE.npz", allow_pickle=False
        ) as start:
            trace = {key: data[key] for key in ("qpos", "qvel", "ctrl")}
            actual_actor = evaluator.actor_at(setup["actor"], data["time"])
            assert float(np.max(abs(actual_actor - data["mocap_pos"][:, 0, :2]))) <= 1e-7
            saved = fixture.SavedVehicle(trace, start["state"], packets, commands, setup)
            saved.adapter = evaluator.exact_adapter(policy.ref, setup)
            try:
                policy.execute(saved, policy.dense.Gate(setup), scratch, task, directory)
            except LastRegisteredRoot:
                pass
            assert saved.count == final and list(captured) == list(checkpoints)
            recorded = [json.loads(row) for row in journal.read_text().splitlines()]
            stop = next(i for i, row in enumerate(expected) if row["action"] == "FINISH" and row["native"] == final)
            assert recorded == expected[:stop]
            return setup["actor"], captured, float(saved.maximum_ctrl_error)
    finally:
        policy.refined_forecast = refined


def cross(policy, evaluator, first, second, actor, root):
    items = dict(zip(ARMS, (first, second), strict=True))
    geometry = policy.dense.online.branch.screen
    assert first[0] == second[0]
    truth = evaluator.actor_at(actor, first[0] + .01 * np.arange(len(first[2])))
    result = []
    for path in ARMS:
        _, proof, poses, _, _, footprint = items[path]
        for observation in ARMS:
            _, _, _, lower, upper, _ = items[observation]
            excess = np.min(np.max(np.maximum(lower-truth[:, None, :], truth[:, None, :]-upper), axis=2), axis=1)
            assert float(excess.max()) <= 1e-7
            margin = float(geometry.GEOMETRY.dynamic_lower(
                geometry.motion_tracker, footprint, poses[:, :3], lower, upper).min() - .002)
            decision = bool(proof["measured_settled"] and proof["legal_and_settled"]
                and proof["predicted_goal_distance_m"] <= .45 and proof["predicted_goal_heading_rad"] <= .15
                and min(margin, proof["static_m"]) >= proof["floor_m"])
            if path == observation:
                assert margin == proof["actor_m"] and decision == proof["admitted"]
            result.append({
                "path": path, "envelope": observation, "actor_m": margin, "static_m": proof["static_m"],
                "predicted_goal_distance_m": proof["predicted_goal_distance_m"], "numeric_gate_pass": decision,
                "actual_actor_coverage_excess_m": max(0., float(excess.max())), "offline_substitution": path != observation,
            })
    return {"native": root, "rows": result}


def main():
    assert sys.argv[1:] == ["frozen", "compute"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks
    policy = load(EXP / "v2450_a_bounded_causal_timing_transfer/continuation.py")
    fixture = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    evaluator = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    outcomes = []
    with locks():
        proof = policy.ref.read(OUT / "SOURCE_READBACK.json")
        assert all(policy.dense.online.branch.sha(ROOT / name) == value for name, value in proof["files"].items())
        for label, folder, _, checkpoints in CELLS:
            arms = [audit_roots(policy, fixture, evaluator, folder / arm, checkpoints,
                               OUT / "reconstruction" / label / arm) for arm in ARMS]
            (actor, first, first_error), (other_actor, second, second_error) = arms
            assert actor == other_actor
            comparisons = [cross(policy, evaluator, first[tick], second[tick], actor, tick) for tick in checkpoints]
            outcomes.append({"cell": label, "comparisons": comparisons,
                             "max_allocator_error": max(first_error, second_error)})
        (OUT / "drive").mkdir()
        policy.dense.online.branch.write(OUT / "drive/RESULT.json", {
            "passed": True, "new_physical_steps": 0, "new_formal_tasks": 0,
            "archived_root_checks": sum(2 * len(item["comparisons"]) for item in outcomes),
            "cells": outcomes,
        })


if __name__ == "__main__":
    main()
