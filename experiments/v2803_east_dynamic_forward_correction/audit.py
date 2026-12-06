"""Independently audit the terminal arc against its recorded causal authority."""
import math
import os
from pathlib import Path
import sys

import numpy as np

from dispatch import ANCHOR, EXP, HERE, MOTION, START, STOP, load


def audit(drive):
    fixture = load(HERE / "run.py", "east_dynamic_terminal_capture_fixture")
    pair = fixture.comparison()
    _, capture, worker, environment = pair.modules()
    import policy

    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    setup = base.read(drive / "vehicle/SETUP.json")
    assert setup == base.read(ANCHOR / "vehicle/SETUP.json")
    old, old_state, old_packets, old_commands, old_contacts = pair.tape(ANCHOR)
    vehicle, trace, state, packets, commands, contacts = worker.prefix.recorded_vehicle(drive / "vehicle", setup, environment[1])
    end = START + MOTION + STOP
    assert np.array_equal(old_state, state) and trace.keys() == old.keys()
    assert all(np.array_equal(trace[key][:START], old[key]) for key in old)
    assert packets[:len(old_packets)] == old_packets and contacts[:START + 1] == old_contacts
    assert [row[1:] for row in commands[:START]] == [row[1:] for row in old_commands]
    assert [p["native_tick"] for p in packets] == list(range(0, end + 1, 5))
    assert len(commands) == len(trace["time"]) == end and len(contacts) == end + 1
    forbidden = {"robot_obstacle_contact", "robot_obstacle_penetration", "unknown_contact", "robot_self_contact"}
    assert all(contact[2] not in forbidden for tick in contacts for contact in tick)
    assert float(trace["clearance"].min()) >= .15 and float(trace["self_margin"].min()) >= -1e-10
    original = pair.scoped(EXP / "v2710_north_dynamic_moving_reference", "audit.py", "east_terminal_independent_lidar")
    original.check_sensor_prefix(packets, setup["actor"], setup, trace, state, worker.exact)
    fixture.rebuild_saved(vehicle, commands[:START])
    event, authority, requests = fixture.certify(base, pair, capture, worker, environment, policy, vehicle, setup)
    assert event == base.read(drive / "CORRECTION_AUTHORITY.json")
    assert event == base.read(drive / "PREFLIGHT.json")["prediction"]
    assert [row[1:3] for row in commands[START:]] == requests.tolist()
    assert all(not row[5] for row in commands[START:])
    packet = vehicle.sensor_rows[-1]
    native, poses, tube, minimum = authority
    assert native == START and len(poses) == MOTION + STOP + 1
    truth = worker.exact.actor_at(setup["actor"], packet["time"] + setup["dt"] * np.arange(len(poses)))
    low, high = tube["lo"], tube["hi"]
    gap = max(0., float(np.maximum(low - truth[:, None], truth[:, None] - high).max(axis=2).min(axis=1).max()))
    qpos = trace["qpos"][START - 1:]
    yaw = np.arctan2(2 * (qpos[:, 3] * qpos[:, 6] + qpos[:, 4] * qpos[:, 5]),
                     1 - 2 * (qpos[:, 5]**2 + qpos[:, 6]**2))
    error = yaw - poses[:, 2]
    drift = np.linalg.norm(qpos[:, :2] - poses[:, :2], axis=1)
    drift += math.hypot(.44, .375) * np.abs(np.arctan2(np.sin(error), np.cos(error)))
    reserve = minimum - .15 - float(drift.max())
    assert gap <= 1e-7 and reserve >= 0.
    fixture.rebuild_saved(vehicle, commands[START:])
    assert pair.stopped(vehicle) and vehicle.count == end and vehicle.maximum_ctrl_error == 0.
    assert np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03
    assert abs(trace["qvel"][-50:, 5]).max() <= .03
    controls = trace["ctrl"][START - 1:, setup["actuator_ids"]]
    limits = np.asarray(setup["limits"])
    assert np.all(controls >= limits[:, 0] - 1e-8) and np.all(controls <= limits[:, 1] + 1e-8)
    assert np.all(np.abs(np.diff(controls, axis=0)) <= np.asarray(setup["slew_per_second"]) * setup["dt"] + 1e-8)
    result = {"passed": True, "matched_prefix_native": START, "new_motion_native": MOTION, "complete_stop_native": STOP,
              "verified_sensor_packets": len(packets), "minimum_new_clearance_m": float(trace["clearance"][START:].min()),
              "maximum_actor_coverage_gap_m": gap, "minimum_physical_reserve_m": reserve,
              "maximum_actuator_error": vehicle.maximum_ctrl_error}
    base.record.save(drive / "TRAJECTORY_AUDIT.json", base.record.transport.encoded(result))


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {2}
    sys.path.insert(1, str(EXP / "v2281_strong_common_comparison"))
    audit(Path(sys.argv[1]))
