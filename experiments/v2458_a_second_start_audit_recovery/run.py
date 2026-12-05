"""Reconstruct the original causal audit into a separate output scope."""
import gzip
import json
import math
import os
import sys

import numpy as np

from dispatch import ARMS, CASE, CELL, EXP, OUT, ROOT, load


def scan_rows(path):
    with gzip.open(path / "SENSORS.json.gz", "rt") as stream:
        return json.load(stream)


def audit_arm(policy, fixture, exact, arm, reference):
    directory = CELL / arm
    scope = directory / CASE / "NAVIGATE/drive"
    files = scope / "vehicle"
    output = OUT / arm
    output.mkdir()
    setup = policy.ref.read(files / "SETUP.json")
    task = policy.ref.read(directory / "CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    commands = policy.ref.read(files / "BODY_COMMANDS.json")
    packets = scan_rows(files)
    assert packets[0] == scan_rows(reference)[0]
    with np.load(files / "NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
        files / "INITIAL_STATE.npz", allow_pickle=False
    ) as initial, np.load(reference / "INITIAL_STATE.npz", allow_pickle=False) as reset:
        assert initial.files == reset.files
        assert all(np.array_equal(initial[key], reset[key]) for key in initial.files)
        traces = {key: data[key] for key in data.files}
        vehicle = fixture.SavedVehicle(traces, initial["state"], packets, commands, setup)
    assert setup["model_sha256"] == policy.ref.read(reference / "SETUP.json")["model_sha256"]
    vehicle.adapter = exact.exact_adapter(policy.ref, setup)
    actor = setup["actor"]
    actual_actor = exact.actor_at(actor, traces["time"])
    assert float(np.max(abs(actual_actor - traces["mocap_pos"][:, 0, :2]))) <= 1e-7
    q = traces["qpos"]
    yaw = np.arctan2(2*(q[:, 3]*q[:, 6]+q[:, 4]*q[:, 5]), 1-2*(q[:, 5]**2+q[:, 6]**2))
    clearance = float(traces["clearance"].min())
    assert clearance >= .15-1e-8 and float(traces["self_margin"].min()) >= -1e-10
    spans = []

    def audit_span(start, end, root, proof, poses, lower, upper):
        assert (spans[-1]["end"] if spans else 0) == start and end > start
        truth = exact.actor_at(actor, packets[root//5]["time"]+.01*np.arange(len(poses)))
        excess = np.min(np.max(np.maximum(lower-truth[:, None, :], truth[:, None, :]-upper), axis=2), axis=1)
        projected = poses[start-root+1:end-root+1, :3]
        angle = yaw[start:end] - projected[:, 2]
        error = np.linalg.norm(q[start:end, :2]-projected[:, :2], axis=1)
        error += math.hypot(.44, .375) * abs(np.arctan2(np.sin(angle), np.cos(angle)))
        coverage_excess = max(0., float(excess.max()))
        reserve = min(proof["actor_m"], proof["static_m"]) - .15 - float(error.max())
        assert coverage_excess <= 1e-7 and reserve >= 0.
        spans.append({"start": start, "end": end, "source_root_native": root,
                      "forecast_excess_m": coverage_excess, "certified_reserve_m": reserve})

    policy.OUT = directory
    normal, end = policy.execute(vehicle, policy.dense.Gate(setup), output, task, audit=audit_span)
    journal = output / "ACTIVE_OBSERVATION.jsonl"
    assert journal.read_bytes() == (scope / journal.name).read_bytes()
    counts = policy.ref.read(scope / "CAPABILITY_SUMMARY.json")
    assert vehicle.count == len(commands) == counts["actual_native"] == normal + policy.STOP
    assert normal == counts["normal_native"] and counts["stop_native"] == policy.STOP
    assert counts["bad_contacts"] == 0 and spans[-1]["end"] == vehicle.count
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[normal:])
    assert policy.dense.online.rules.settled(traces["qvel"][-policy.dense.online.rules.SETTLED_WINDOW:])
    distance = math.dist(q[-1, :2], task["goal_xy"])
    heading = abs(math.remainder(float(yaw[-1])-task["goal_yaw"], math.tau))
    speed = float(np.linalg.norm(traces["qvel"][-1, :2]))
    arrival = distance <= .45 and heading <= .15 and speed <= .03
    decisions = [row for line in journal.read_text().splitlines()
                 if (row := json.loads(line))["action"] == "FINISH"]
    classification = "arrival" if arrival else ("other_nonarrival" if end == "CERTIFIED_A_NAVIGATION"
                                                 else "safety_refusal")
    return {
        "original_classification": "technical_censor", "recovered_physical_classification": classification,
        "actual_native": vehicle.count, "complete_stop_native": policy.STOP, "bad_contacts": 0,
        "termination": end, "terminal_distance_m": distance, "terminal_heading_rad": heading,
        "terminal_speed_m_s": speed, "physical_clearance_m": clearance, "max_allocator_error": vehicle.maximum_ctrl_error,
        "same_initial_state_and_first_packet": True, "decisions": decisions, "verified_spans": spans,
    }


def main():
    assert sys.argv[1:] == ["original", "audit"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    policy = load(EXP / "v2443_second_a_paired_navigation/run.py")
    fixture = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks
    reference = CELL / CASE / "REFERENCE/drive/vehicle"
    with locks():
        proof = policy.ref.read(OUT / "SOURCE_READBACK.json")
        assert all(policy.dense.online.branch.sha(ROOT / name) == digest
                   for name, digest in proof["files"].items())
        outcomes = {arm: audit_arm(policy, fixture, exact, arm, reference) for arm in ARMS}
        (OUT / "drive").mkdir()
        policy.dense.online.branch.write(OUT / "drive/RESULT.json", {
            "passed": True, "new_physical_steps": 0, "new_formal_tasks": 0, "arms": outcomes,
        })


if __name__ == "__main__":
    main()
