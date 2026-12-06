"""Reconstruct each selected authority and independently check the actual tape."""
import json
import math
from pathlib import Path
import sys

import numpy as np

from dispatch import ANCHORS, EXP, HERE, MOVING, ROOT_TICKS, ZERO, load


def audit(drive, phase, method):
    pair = load(HERE / "run.py", "phase_north_pair_capture")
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
    last, span_count, max_gap, reserve = prefix, 0, 0., None

    def authority(begin, end, bound):
        nonlocal last, span_count, max_gap, reserve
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
        margin = minimum - .15 - float(drift.max())
        assert gap <= 1e-7 and margin >= 0., (begin, end, gap, margin)
        max_gap = max(max_gap, gap)
        reserve = margin if reserve is None else min(reserve, margin)
        last, span_count = end, span_count + 1

    replies = drive / "NATIVE_REPLIES.jsonl"
    reconstructed = drive / "RECONSTRUCTED_DECISIONS.jsonl"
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
    result = {"passed": True, "matched_prefix_native": prefix, "verified_sensor_packets": len(packets),
              "verified_authority_spans": span_count, "maximum_actor_coverage_gap_m": max_gap,
              "minimum_physical_reserve_m": reserve, "maximum_actuator_error": vehicle.maximum_ctrl_error,
              "complete_stop_native": pair.STOP}
    base.record.save(drive / "TRAJECTORY_AUDIT.json", base.record.transport.encoded(result))


if __name__ == "__main__":
    audit(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
