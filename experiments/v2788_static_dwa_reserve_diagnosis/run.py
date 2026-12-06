"""Reconstruct static commitment and reserve from the sealed DWA tape."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import CASE, DRIVE, EXP, OUT, PRIOR, ROOT, load


def inputs():
    original = sys.modules["dispatch"]
    try:
        capture = load(EXP / PRIOR.name / "dispatch.py", "phase_static_dwa_config")
        capture.bind_case(CASE)
        sys.modules["dispatch"] = capture
        static = load(capture.ORIGINAL / "static_policy.py", "phase_static_dwa_policy")
        runner = static.frozen_reference("run.py", "phase_static_dwa_signed_predictor")
    finally:
        sys.modules["dispatch"] = original
    return static, runner


def shorter(static, runner, policy, fixed, vehicle, task, field, public, row, predicted, margins):
    root = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
    assert root["native_tick"] == 10200
    origin_distance = math.dist(vehicle.body()[:2], task["goal_xy"])
    checks = []
    for duration in (2100, 1600, 800, 400, 160, 80, 5):
        initial = fixed.rpccr_pose.initial(root)
        initial["state"][4] = root["lateral_m_s"]
        predictor = runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)
        requests = np.vstack((np.broadcast_to(row["command"], (duration, 2)), np.zeros((static.STOP, 2))))
        proof, poses = runner.certify(predictor, requests, 1, field, policy, public)
        assert np.array_equal(poses[1:duration + 1], predicted[:duration])
        if duration == 2100:
            assert proof == row["proof"]
        progress = origin_distance - math.dist(poses[-1, :2], task["goal_xy"])
        checks.append({"motion_native": duration, "predicted_proof": proof,
                       "predicted_progress_m": progress, "eligible": proof["admitted"] and progress >= .005,
                       "measured_movement_prefix_reserve_m": float(margins[:duration].min())})
    return checks


def diagnose(base, output):
    static, runner = inputs()
    capture = static.capture_policy()
    modules = runner.committed.reference.modules()
    _, dense, fixed, _ = modules
    import policy

    setup = base.read(DRIVE / "vehicle/SETUP.json")
    vehicle, trace, initial, packets, commands, contacts = runner.worker.prefix.recorded_vehicle(DRIVE / "vehicle", setup, dense)
    public = runner.worker.public_setup(setup)
    field = policy.Gate(public).footprint
    actual = runner.committed.shared.poses(trace["qpos"])
    scope = static.QUALIFICATION / CASE
    task = base.read(scope / "TASK.json")
    assert not task["dynamic"] and setup["actor"] is None
    with np.load(scope / "REFERENCE/drive/vehicle/INITIAL_STATE.npz", allow_pickle=False) as zero:
        assert np.array_equal(initial, zero["state"])
    assert len(commands) == len(actual) == 14585 and len(contacts) == len(actual) + 1
    assert [row["native_tick"] for row in packets] == list(range(0, len(actual) + 1, 5))
    assert float(trace["clearance"].min()) >= .15 and float(trace["self_margin"].min()) >= -1e-10
    assert all(c[2] not in {"robot_obstacle_contact", "robot_obstacle_penetration", "unknown_contact", "robot_self_contact"}
               for tick in contacts for c in tick)
    assert all(row[1:3] == [0., 0.] and row[5] is False for row in commands[-static.STOP:])
    journal = DRIVE / "SIGNED_BLOCKS.jsonl"
    events = [json.loads(line) for line in journal.read_text().splitlines()]
    original, = [row for row in events if row["kind"] == "motion" and row["native"] == 10200]
    assert original["motion_native"] == 2100
    last, spans, alternatives = 0, [], []

    def authority(begin, end, contract):
        nonlocal last, alternatives
        origin, poses, proof = contract
        assert last == begin and origin <= begin < end <= origin + len(poses) - 1 and proof["admitted"]
        bounds = policy.pose_values(field, poses) - runner.committed.shared.GEOMETRY_PADDING
        assert abs(float(bounds.min()) - proof["static_lower_m"]) <= 1e-10
        section = slice(begin - origin + 1, end - origin + 1)
        predicted = poses[section]
        delta = actual[begin:end, 2] - predicted[:, 2]
        position_error = np.linalg.norm(actual[begin:end, :2] - predicted[:, :2], axis=1)
        angle_error = np.abs(np.arctan2(np.sin(delta), np.cos(delta)))
        drift = np.hypot(.44, .375) * angle_error + position_error
        margin = bounds[section] - .15 - drift
        worst = int(np.argmin(margin))
        first_failure = np.flatnonzero(margin < 0.)
        spans.append({"begin_native": begin, "end_native": end, "certificate_minimum_m": proof["static_lower_m"],
                      "minimum_reserve_m": float(margin[worst]), "worst_native": begin + worst + 1,
                      "first_failure_native": begin + int(first_failure[0]) + 1 if first_failure.size else None,
                      "predicted_clearance_at_worst_m": float(bounds[section][worst]),
                      "measured_clearance_at_worst_m": float(trace["clearance"][begin + worst]),
                      "position_error_at_worst_m": float(position_error[worst]),
                      "heading_error_at_worst_rad": float(angle_error[worst]),
                      "negative_reserve_steps": int(first_failure.size)})
        if begin == 10200:
            alternatives = shorter(static, runner, policy, fixed, vehicle, task, field, public, original, predicted, margin)
        last = end

    rebuilt = output / "RECONSTRUCTED_SIGNED_BLOCKS.jsonl"
    with (DRIVE / "NATIVE_REPLIES.jsonl").open() as stream:
        def query(plant, packet, route, attempt):
            row = json.loads(stream.readline())
            assert row["native"] == plant.count and row["attempt"] == attempt
            assert row["route_index"] == route["cursor"] and row["observation_sha256"] == static.observation_hash(packet)
            return row["response"]

        observed = static.execute(runner, capture, vehicle, setup, modules, rebuilt, "DWA", query, authority)
        assert not stream.readline()
    assert rebuilt.read_bytes() == journal.read_bytes() and vehicle.count == last == len(commands)
    assert vehicle.maximum_ctrl_error <= 1e-8 and observed["stop_native"] == static.STOP
    failed = next(row for row in spans if row["minimum_reserve_m"] < 0.)
    assert (failed["begin_native"], failed["end_native"]) == (10200, 12300)
    assert abs(failed["minimum_reserve_m"] - (-0.0006613942466199563)) <= 1e-12 and len(alternatives) == 7
    base.record.save(output / "RESULT.json", base.record.transport.encoded({
        "completed": True, "original_classification": "technical_censor", "observed_terminal": observed,
        "first_failed_span": failed, "authority_spans": spans, "same_reply_duration_screen": alternatives,
        "minimum_physical_clearance_m": float(trace["clearance"].min()),
        "maximum_actuator_error": vehicle.maximum_ctrl_error, "recorded_lidar_packets": len(packets),
        "new_vehicle_steps": 0, "new_physical_replay_steps": 0, "new_native_queries": 0,
        "new_formal_assignments": 0,
    }))


if __name__ == "__main__":
    assert sys.argv[1:] == ["saved", "diagnose"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, digest in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        out = OUT / "drive"
        out.mkdir()
        try:
            diagnose(base, out)
        except Exception as error:
            base.record.save(out / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0,
            }))
            raise
