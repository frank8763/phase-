"""Verify the recorded proposal at the last refusal and at the actual stop."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import EAST, EXP, FULL, OUT, ROOT, load


def compare(root, origin, requests, task, bounds, worker, fixed, policy, field, public):
    n = len(requests) + 1
    proof, _, predicted = worker.committed.sequence_proof(
        fixed, worker.exact, public, policy, field, root, (bounds[0][:n], bounds[1][:n]), requests)
    progress = origin - math.dist(predicted[-1, :2], task["goal_xy"])
    return {"proof": proof, "predicted_goal_progress_m": progress,
            "positive_and_admitted": proof["admitted"] and progress >= .005}


def screen(base, pair, capture, worker, environment, policy, label):
    drive = EAST / label / "drive"
    original = base.read(drive / "RESULT.json")
    if original["classification"] != "safety_refusal" or original["termination"] != "no_admitted_rpccr_profile":
        return {"status": "source_outcome_outside_screen", "classification": original["classification"]}
    brake = pair.STOP
    refusal_tick, final_tick = original["physical_steps"] - brake, original["physical_steps"]
    decisions = [json.loads(line) for line in (drive / "DECISIONS.jsonl").read_text().splitlines()]
    recorded = {row["motion_native"]: row for row in decisions if row.get("native") == refusal_tick and row["kind"] == "candidate"}
    replies = [json.loads(line) for line in (drive / "NATIVE_REPLIES.jsonl").read_text().splitlines()]
    reply, = [row for row in replies if row["native"] == refusal_tick and row["attempt"] == 0]
    block = pair.scoped(EXP / "v2671_vertical_equal_long_four_methods", "block_policy.py", "phase_v2736_archived_profile_decoder")
    block.DURATIONS = capture.DURATIONS
    profile = block.profile_prefix(reply["response"]["profile"])
    requests = {length: np.vstack((profile[:length], np.zeros((brake, 2)))) for length in capture.DURATIONS if length <= len(profile)}
    assert requests.keys() == recorded.keys()
    for length, controls in requests.items():
        assert worker.committed.digest(controls) == recorded[length]["requests_sha256"]
    task = pair.public_task(pair.ZERO / original["phase"] / "TASK.json")
    setup = base.read(drive / "vehicle/SETUP.json")
    _, dense, fixed, _ = environment
    public = {key: setup[key] for key in pair.reference.PUBLIC_KEYS}
    field = policy.Gate(public).footprint
    saved = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    trace, state, packets, commands, _ = pair.tape(drive)
    assert len(commands) == final_tick and np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03
    assert all(row[1:3] == [0., 0.] and row[5] is False for row in commands[refusal_tick:])
    vehicle = saved.SavedVehicle(trace, state, packets, commands, setup)
    vehicle.adapter = worker.exact.exact_adapter(dense.ref, setup)
    actor = pair.axis.FixedXAxisGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    ages = np.arange(capture.DURATIONS[0] + brake + 1) * worker.committed.shared.DT
    history, rows = [], {}
    for tick in range(final_tick + 1):
        if tick % 5 == 0:
            packet = vehicle.scan()
            actor.observe({name: packet[name] for name in ("native_tick", "time", "xy", "yaw", "ranges")})
            estimate = actor.axis_gate.estimate
            if estimate is not None and tick % 50 == 0:
                cells = np.asarray(estimate["outer_state_cells"])
                history.append((packet["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
        if tick in (refusal_tick, final_tick):
            clock = packet["time"]
            root = fixed.live_origin(vehicle, clock)
            origin = math.dist(vehicle.body()[:2], task["goal_xy"])
            if tick == final_tick:
                assert pair.stopped(vehicle) and abs(origin - original["terminal_distance_m"]) <= 1e-10
            envelopes = worker.committed.shared.hull(actor, history, clock, ages, worker.periodic, policy.union_belief)
            full = next(key for key in ("periodic_history", "axis_cells", "public_strip") if envelopes[key] is not None)
            axis = next(key for key in ("axis_cells", "public_strip") if envelopes[key] is not None)
            snapshots = {}
            for arm, mode in (("full", full), ("axis", axis)):
                bounds = envelopes[mode]
                candidates = {length: compare(root, origin, controls, task, bounds, worker, fixed, policy, field, public)
                              for length, controls in requests.items()}
                truth = worker.exact.actor_at(setup["actor"], clock + ages)
                gap = float(max(0., np.maximum(bounds[0] - truth, truth - bounds[1]).max()))
                snapshots[arm] = {"mode": mode, "candidates": candidates, "actor_coverage_gap_m": gap,
                                  "certified_positive_durations": [length for length, row in candidates.items()
                                                                   if row["positive_and_admitted"] and gap <= 1e-7]}
            if tick == refusal_tick:
                for length, record in recorded.items():
                    proof = snapshots["full"]["candidates"][length]["proof"]
                    assert proof == record["proof"], length
                    assert not proof["admitted"]
            rows["refusal" if tick == refusal_tick else "after_stop"] = {"native": tick, "arms": snapshots}
        if tick < final_tick:
            command = commands[tick]
            vehicle.step(command[1], command[2], command[5])
    assert vehicle.count == final_tick and vehicle.maximum_ctrl_error == 0.
    return {"status": "screened", "refusal_and_stop": rows, "new_physical_steps": 0, "new_proposal_calls": 0}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, digest in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        path = EXP / EAST.name
        previous = sys.modules["dispatch"]
        try:
            sys.modules["dispatch"] = load(path / "dispatch.py", "phase_v2736_east_pair_inputs")
            pair = load(path / "run.py", "phase_v2736_east_pair")
        finally:
            sys.modules["dispatch"] = previous
        _, capture, worker, environment = pair.modules()
        import policy

        available = base.read(OUT / "INPUTS.json")
        results = {label: screen(base, pair, capture, worker, environment, policy, label) if available[label]
                   else {"status": "source_unqualified"} for label in FULL}
        drive = OUT / "drive"
        drive.mkdir()
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({"pairs": results, "new_physical_steps": 0,
                         "new_proposal_calls": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
