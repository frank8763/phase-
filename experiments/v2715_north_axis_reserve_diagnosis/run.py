"""Diagnose block-wide and per-tick execution reserve from the same tape."""
import json
import math
import sys

import numpy as np

from dispatch import ANCHORS, CAPTURE, EXP, FAILED, MOVING, OUT, ROOT_TICKS, ZERO, load


def audit(drive, phase, method, output):
    dispatch = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(CAPTURE / "dispatch.py")
        pair = load(CAPTURE / "run.py", "phase_north_pair_capture")
    finally:
        sys.modules["dispatch"] = dispatch
    _, capture, worker, environment = pair.modules()
    exact = worker.exact
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    original = pair.scoped(EXP / MOVING.name, "audit.py", "phase_north_sensor_audit")
    saved = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    setup = base.read(drive / "vehicle/SETUP.json")
    trace, state, packets, commands, contacts = pair.tape(drive)
    prefix = ROOT_TICKS[phase]
    source_trace, source_state, source_packets, source_commands, source_contacts = pair.tape(ANCHORS[phase])
    assert np.array_equal(state, source_state) and packets[:len(source_packets)] == source_packets
    assert contacts[:prefix + 1] == source_contacts
    assert [row[1:] for row in commands[:prefix]] == [row[1:] for row in source_commands]
    for name, values in source_trace.items():
        assert np.array_equal(trace[name][:prefix], values), name
    qpos, qvel, clock = (trace[name] for name in ("qpos", "qvel", "time"))
    assert len(commands) == len(qpos) and len(contacts) == len(qpos) + 1
    assert [packet["native_tick"] for packet in packets] == list(range(0, len(qpos) + 1, 5))
    assert float(trace["clearance"].min()) >= .15 and float(trace["self_margin"].min()) >= -1e-10
    forbidden = {"robot_obstacle_contact", "robot_obstacle_penetration", "unknown_contact", "robot_self_contact"}
    assert all(contact[2] not in forbidden for tick in contacts for contact in tick)
    assert np.linalg.norm(qvel[-50:, :2], axis=1).max() <= .03 and abs(qvel[-50:, 5]).max() <= .03
    original.check_sensor_prefix(packets, setup["actor"], setup, trace, state, exact)
    vehicle = saved.SavedVehicle(trace, state, packets, commands, setup)
    vehicle.adapter = exact.exact_adapter(environment[1].ref, setup)
    for row in commands[:prefix]:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(row[1], row[2], row[5])
    vehicle.scan()
    assert vehicle.count == prefix and pair.stopped(vehicle)

    yaw = np.arctan2(2 * (qpos[:, 3] * qpos[:, 6] + qpos[:, 4] * qpos[:, 5]),
                     1 - 2 * (qpos[:, 5]**2 + qpos[:, 6]**2))
    import policy

    field = policy.Gate({key: setup[key] for key in pair.PUBLIC_KEYS}).footprint
    last = prefix
    spans = []

    def authority(begin, end, bound):
        nonlocal last
        root, poses, tube, minimum = bound
        lower, upper = tube["lo"], tube["hi"]
        assert root <= begin == last < end <= root + len(poses) - 1
        assert root > 0 and len(lower) == len(upper) == len(poses)
        true = exact.actor_at(setup["actor"], clock[root - 1] + setup["dt"] * np.arange(len(poses)))
        gap = max(0., float(np.maximum(lower - true[:, None], true[:, None] - upper).max(axis=2).min(axis=1).max()))
        predicted = poses[begin - root + 1:end - root + 1]
        heading = predicted[:, 2] - yaw[begin:end]
        drift = np.linalg.norm(qpos[begin:end, :2] - predicted[:, :2], axis=1)
        drift += math.hypot(.44, .375) * np.abs(np.arctan2(np.sin(heading), np.cos(heading)))
        offset = slice(begin - root + 1, end - root + 1)
        bounds = (lower[offset, 0], upper[offset, 0])
        static = policy.pose_values(field, predicted) - worker.committed.shared.GEOMETRY_PADDING
        actor = policy.motion_tracker.paired_rectangle_clearance(
            field, predicted, (bounds[0] + bounds[1]) / 2, (bounds[1] - bounds[0]) / 2,
        ) - worker.committed.shared.PADDING
        pointwise = np.minimum(static, actor) - .15 - drift
        peak, worst = int(np.argmax(drift)), int(np.argmin(pointwise))
        spans.append({
            "begin_native": begin, "end_native": end,
            "actor_coverage_gap_m": gap,
            "block_reserve_m": minimum - .15 - float(drift[peak]),
            "pointwise_reserve_m": float(pointwise[worst]),
            "worst_pointwise_native": begin + worst + 1,
            "maximum_drift_m": float(drift[peak]), "maximum_drift_native": begin + peak + 1,
            "actual_minimum_clearance_m": float(trace["clearance"][begin:end].min()),
        })
        last = end

    replies = drive / "NATIVE_REPLIES.jsonl"
    reconstructed = output / "RECONSTRUCTED_DECISIONS.jsonl"
    with replies.open() as stream:
        def query(plant, packet, route, attempt):
            row = json.loads(stream.readline())
            assert row["native"] == plant.count and row["attempt"] == attempt
            assert row["route_index"] == route["cursor"] and row["observation_sha256"] == capture.identity(packet)
            return row["response"]

        outcome = pair.execute(vehicle, setup, pair.public_task(ZERO / phase / "TASK.json"), environment,
                               worker, capture, method, reconstructed, query, authority)
        assert not stream.readline()
    assert reconstructed.read_bytes() == (drive / "DECISIONS.jsonl").read_bytes()
    assert last == len(qpos) == vehicle.count == outcome["physical_steps"]
    assert all(command[1:3] == [0., 0.] and command[5] is False for command in commands[-pair.STOP:])
    first = next(row for row in spans if row["block_reserve_m"] < 0.)
    assert first["begin_native"] == 4460 and first["end_native"] == 7860
    assert abs(first["block_reserve_m"] - (-0.020139483190059565)) <= 1e-12
    result = {
        "completed": True, "original_classification": "technical_censor",
        "verified_sensor_packets": len(packets), "reconstructed_spans": spans,
        "minimum_block_reserve_m": min(row["block_reserve_m"] for row in spans),
        "minimum_pointwise_reserve_m": min(row["pointwise_reserve_m"] for row in spans),
        "maximum_actor_coverage_gap_m": max(row["actor_coverage_gap_m"] for row in spans),
        "maximum_actuator_error": vehicle.maximum_ctrl_error,
        "observed_termination": outcome["termination"],
        "new_physical_steps": 0, "new_solver_calls": 0,
    }
    base.record.save(output / "RESULT.json", base.record.transport.encoded(result))


def main():
    import hashlib
    import os

    assert sys.argv[1:] == ["east-rp-ccr-axis", "diagnose"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(OUT.parents[1])
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    root = OUT.parents[1]
    with base.locks():
        for name, expected in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((root / name).read_bytes()).hexdigest() == expected, name
        output = OUT / "drive"
        output.mkdir()
        audit(FAILED / "east-rp-ccr-axis/drive", "horizontal_east_limit", "RP-CCR-AXIS", output)


if __name__ == "__main__":
    main()
