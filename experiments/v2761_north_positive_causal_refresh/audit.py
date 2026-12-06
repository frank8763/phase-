"""Audit the new stationary interval against the saved authority and causal lidar."""
import json
import math
from pathlib import Path
import sys

import numpy as np

from dispatch import ANCHOR, EXP, PRIOR_SCREEN, load
from run import START, STOP, authority, comparison


def write_audit(drive):
    pair = comparison()
    _, capture, worker, environment = pair.modules()
    import policy

    _, dense, _, _ = environment
    old, initial, old_packets, old_commands, old_contacts = pair.tape(ANCHOR)
    trace, state, packets, commands, contacts = pair.tape(drive)
    assert np.array_equal(state, initial) and len(commands) == len(trace["time"]) == START + STOP
    assert set(trace) == set(old) and all(np.array_equal(trace[key][:START], old[key]) for key in old)
    assert packets[:START // 5 + 1] == old_packets and contacts[:START + 1] == old_contacts
    assert [row[1:] for row in commands[:START]] == [row[1:] for row in old_commands]
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[START:])
    assert [row["native_tick"] for row in packets] == list(range(0, START + STOP + 1, 5))
    assert len(contacts) == START + STOP + 1
    assert len(packets) - len(old_packets) == STOP // 5
    setup = json.loads((drive / "vehicle/SETUP.json").read_bytes())
    original = pair.scoped(EXP / "v2710_north_dynamic_moving_reference", "audit.py", "phase_v2761_sensor_audit")
    original.check_sensor_prefix(packets, setup["actor"], setup, trace, state, worker.exact)
    saved = load(EXP / "v2352_online_entry_trace_validation/screen.py", "phase_v2761_replay_view")
    vehicle = saved.SavedVehicle(trace, state, packets, commands, setup)
    vehicle.adapter = worker.exact.exact_adapter(dense.ref, setup)
    for row in commands[:START]:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(row[1], row[2], row[5])
    vehicle.scan()
    assert pair.stopped(vehicle)
    packet, mode, proof, certificate = authority(vehicle, setup, capture, worker, environment, policy)
    source = json.loads((PRIOR_SCREEN / "drive/RESULT.json").read_bytes())["roots"]["positive-rp-ccr"]
    recorded = json.loads((drive / "REFRESH_AUTHORITY.json").read_bytes())
    assert recorded["proof"] == proof == source["standalone_brakes"][mode]
    assert recorded["observation_sha256"] == capture.identity(packet)
    assert recorded["forecast_mode"] == mode and recorded["start_native"] == START
    assert recorded["end_native"] == START + STOP and proof["admitted"]
    native, poses, tube, lower = certificate
    assert native == START and len(poses) == STOP + 1
    truth = worker.exact.actor_at(setup["actor"], packet["time"] + setup["dt"] * np.arange(len(poses)))
    lo, hi = tube["lo"], tube["hi"]
    gap = max(0., float(np.maximum(lo - truth[:, None], truth[:, None] - hi).max(axis=2).min(axis=1).max()))
    qpos = trace["qpos"][START - 1:]
    yaw = np.arctan2(2 * (qpos[:, 3] * qpos[:, 6] + qpos[:, 4] * qpos[:, 5]),
                     1 - 2 * (qpos[:, 5]**2 + qpos[:, 6]**2))
    dyaw = yaw - poses[:, 2]
    drift = np.linalg.norm(qpos[:, :2] - poses[:, :2], axis=1)
    drift += math.hypot(.44, .375) * np.abs(np.arctan2(np.sin(dyaw), np.cos(dyaw)))
    reserve = lower - .15 - float(drift.max())
    assert gap <= 1e-7 and reserve >= 0.
    for row in commands[START:]:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(row[1], row[2], row[5])
    vehicle.scan()
    assert vehicle.count == START + STOP and pair.stopped(vehicle)
    assert np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03
    assert abs(trace["qvel"][-50:, 5]).max() <= .03
    ctrls = trace["ctrl"][START - 1:, setup["actuator_ids"]]
    limits = np.asarray(setup["limits"])
    assert np.all(ctrls >= limits[:, 0] - 1e-8) and np.all(ctrls <= limits[:, 1] + 1e-8)
    assert np.all(abs(np.diff(ctrls, axis=0)) <= np.asarray(setup["slew_per_second"]) * setup["dt"] + 1e-8)
    assert float(trace["self_margin"].min()) >= -1e-10
    minimum = float(trace["clearance"][START:].min())
    assert minimum >= .15
    forbidden = {"robot_obstacle_contact", "robot_obstacle_penetration", "unknown_contact", "robot_self_contact"}
    assert all(c[2] not in forbidden for frame in contacts for c in frame)
    data = {"passed": True, "matched_prefix_native": START, "new_stationary_native": STOP,
            "new_lidar_packets": STOP // 5, "minimum_new_clearance_m": minimum, "maximum_actor_coverage_gap_m": gap,
            "minimum_physical_reserve_m": reserve, "maximum_actuator_error": vehicle.maximum_ctrl_error}
    (drive / "TRAJECTORY_AUDIT.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    write_audit(Path(sys.argv[1]))
