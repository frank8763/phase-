"""Independently check the signed commands and physical static reserve per step."""
import gzip
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, HERE, SCOPE, STOP, load

runner = load(HERE / "run.py")


def main(drive):
    modules = runner.committed.reference.modules()
    driver, dense, _, _ = modules
    setup = runner.read(drive / "vehicle/SETUP.json")
    saved, trace, initial, packets, commands, contacts = runner.worker.prefix.recorded_vehicle(
        drive / "vehicle", setup, dense)
    assert len(commands) == len(trace["qpos"]) and len(contacts) == len(commands) + 1
    assert [packet["native_tick"] for packet in packets] == list(range(0, len(commands) + 1, 5))
    bad_types = {"robot_obstacle_contact", "robot_obstacle_penetration", "unknown_contact", "robot_self_contact"}
    assert all(contact[2] not in bad_types for contacts_at_tick in contacts for contact in contacts_at_tick)
    assert trace["clearance"].min() >= .15 - 1e-8 and trace["self_margin"].min() >= -1e-10
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[-STOP:])
    with np.load(SCOPE / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as archive:
        assert np.array_equal(archive["state"], initial)
    with gzip.open(SCOPE / "vehicle/SENSORS.json.gz", "rt") as stream:
        assert saved.scan() == json.load(stream)[0]

    sys.path[:0] = [str(EXP / "v733_early_low_translation_scan"),
                    str(EXP.parent / "runtime/mk-mini/training/phase14_lidar_depth_nav/envs")]
    from phase14_sensor_utils import get_lidar_features
    from sensor_model import corrupt
    import policy

    qpos, time = trace["qpos"], trace["time"]
    known = setup["known"]
    rect = np.asarray(known["known_rectangles"], np.float32)
    circle = np.asarray(known["known_circles"], np.float32)
    for packet in packets:
        tick = packet["native_tick"]
        q = qpos[tick - 1] if tick else initial[1:1 + qpos.shape[1]]
        yaw = math.atan2(2 * (q[3] * q[6] + q[4] * q[5]), 1 - 2 * (q[5]**2 + q[6]**2))
        assert packet["time"] == (time[tick - 1] if tick else initial[0])
        assert np.array_equal(q[:2], packet["xy"]) and float(np.float32(yaw)) == packet["yaw"]
        view = SimpleNamespace(robot_xy=np.asarray(q[:2], np.float32), robot_yaw=packet["yaw"], map_min=-5.,
                               map_max=5., rect_obstacles=rect, circle_obstacles=circle)
        raw = get_lidar_features(view, num_rays=32, max_range=3.)
        ranges = corrupt(raw, setup["seed"], setup["noise"]["lidar_call"] + tick // 5, "lidar", 3.) * 3
        assert np.array_equal(raw, packet["raw_lidar"]) and np.array_equal(ranges, packet["ranges"]), tick

    field = policy.Gate(setup).footprint
    shared = runner.committed.shared
    actual = shared.poses(qpos)
    actual_clearance = policy.pose_values(field, actual)
    assert actual_clearance.min() >= .15 - 1e-8
    last, reserves = 0, []

    def audit(begin, end, contract):
        nonlocal last
        origin, poses, proof = contract
        assert last == begin and origin <= begin < end <= origin + len(poses) - 1
        bounds = policy.pose_values(field, poses) - shared.GEOMETRY_PADDING
        assert abs(float(bounds.min()) - proof["static_lower_m"]) <= 1e-10 and proof["admitted"]
        section = slice(begin - origin + 1, end - origin + 1)
        delta = actual[begin:end, 2] - poses[section, 2]
        error = np.linalg.norm(actual[begin:end, :2] - poses[section, :2], axis=1)
        error += np.hypot(.44, .375) * np.abs(np.arctan2(np.sin(delta), np.cos(delta)))
        reserve = float((bounds[section] - .15 - error).min())
        assert reserve >= 0., (begin, end, reserve)
        reserves.append(reserve)
        last = end

    comparison = drive / "RECONSTRUCTED_SIGNED_BLOCKS.jsonl"
    outcome = runner.execute(saved, setup, modules, comparison, audit)
    assert comparison.read_bytes() == (drive / "SIGNED_BLOCKS.jsonl").read_bytes()
    assert last == saved.count == len(commands) and saved.maximum_ctrl_error <= 1e-8
    end = 0
    for segment in outcome["executed_gears"]:
        start = end + segment["motion_native"]
        end = start + STOP
        assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[start:end])
        velocities = trace["qvel"][end - 50:end]
        assert np.linalg.norm(velocities[:, :2], axis=1).max() <= .03
        assert np.abs(velocities[:, 5]).max() <= .03
        assert np.max(np.abs(trace["ctrl"][end - 1, setup["actuator_ids"]][2:])) <= 1e-10
    assert end == len(commands)
    driver.pilot.write(drive / "CAUSAL_AUDIT.json", {
        "passed": True, "physical_steps": last, "verified_sensor_packets": len(packets),
        "minimum_physical_reserve_m": min(reserves), "actuator_reconstruction_error": saved.maximum_ctrl_error})
    driver.pilot.write(drive / "TRAJECTORY_AUDIT.json", {
        "passed": True, "physical_steps": last, "full_stop_native": STOP, "executed_gears": outcome["executed_gears"],
        "minimum_independent_static_clearance_m": float(actual_clearance.min()), "bad_contacts": 0})


if __name__ == "__main__":
    main(Path(sys.argv[1]))
