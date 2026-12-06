"""Independently verify the stationary record, authorization and actual lidar."""
import gzip
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, PRIOR, ROOT, STOP, STRIP, load
from run import certificate_modules, stop_authority


def packets_from(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def verify_sensors(scans, qpos, times, centers, setup):
    sys.path[:0] = [str(EXP / "v733_early_low_translation_scan"),
                    str(ROOT / "runtime/mk-mini/training/phase14_lidar_depth_nav/envs")]
    from phase14_sensor_utils import get_lidar_features
    from sensor_model import corrupt

    known = setup["known"]
    rectangles = np.asarray(known["known_rectangles"], np.float32)
    for packet in scans:
        tick = packet["native_tick"]
        q = qpos[tick]
        yaw = math.atan2(2 * (q[3] * q[6] + q[4] * q[5]), 1 - 2 * (q[5]**2 + q[6]**2))
        assert packet["time"] == times[tick] and np.array_equal(packet["xy"], q[:2])
        assert packet["yaw"] == float(np.float32(yaw))
        circles = [*known["known_circles"], [*centers[tick], setup["actor"]["radius_m"]]]
        sensor = SimpleNamespace(
            robot_xy=np.asarray(q[:2], np.float32), robot_yaw=packet["yaw"], map_min=-5., map_max=5.,
            rect_obstacles=rectangles, circle_obstacles=np.asarray(circles, np.float32),
        )
        raw = get_lidar_features(sensor, num_rays=32, max_range=3.)
        ranges = corrupt(raw, setup["seed"], setup["noise"]["lidar_call"] + tick // 5, "lidar", 3.) * 3
        assert np.array_equal(raw, packet["raw_lidar"]) and np.array_equal(ranges, packet["ranges"]), tick


def audit(drive, key):
    vehicle = drive / "vehicle"
    setup = json.loads((vehicle / "SETUP.json").read_bytes())
    commands = json.loads((vehicle / "BODY_COMMANDS.json").read_bytes())
    scans = packets_from(vehicle / "SENSORS.json.gz")
    contacts = packets_from(vehicle / "CONTACTS.json.gz")
    anchor = PRIOR / key / "REFERENCE/drive"
    assert scans[:1] == packets_from(anchor / "vehicle/SENSORS.json.gz")
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as source, np.load(
        vehicle / "INITIAL_STATE.npz", allow_pickle=False,
    ) as initial, np.load(anchor / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as original:
        trace = dict(source)
        state = initial["state"]
        assert np.array_equal(state, original["state"])
    assert len(commands) == len(trace["time"]) == STOP and len(contacts) == STOP + 1
    assert all(command[1:3] == [0., 0.] and not command[5] for command in commands)
    assert [packet["native_tick"] for packet in scans] == list(range(0, STOP + 1, 5))
    assert np.allclose(trace["time"], setup["dt"] * np.arange(1, STOP + 1), atol=1e-10, rtol=0.)
    forbidden = {"robot_obstacle_contact", "robot_obstacle_penetration", "unknown_contact", "robot_self_contact"}
    assert all(contact[2] not in forbidden for tick in contacts for contact in tick)
    assert float(trace["clearance"].min()) >= .15 and float(trace["self_margin"].min()) >= -1e-10
    last = trace["qvel"][-50:]
    assert np.linalg.norm(last[:, :2], axis=1).max() <= .03 and abs(last[:, 5]).max() <= .03

    times = np.r_[state[0], trace["time"]]
    actor = setup["actor"]
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    centers = exact.actor_at(actor, times)
    mocap_error = float(np.max(abs(centers[1:] - trace["mocap_pos"][:, actor["mocap_id"], :2])))
    assert mocap_error <= 1e-8
    assert np.all((centers[:, 1] >= STRIP[0]) & (centers[:, 1] <= STRIP[1]))
    qpos = np.vstack((state[1:1 + trace["qpos"].shape[1]], trace["qpos"]))
    verify_sensors(scans, qpos, times, centers, setup)

    saved = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    modules = certificate_modules()
    replayed = saved.SavedVehicle(trace, state, scans, commands, setup)
    replayed.adapter = exact.exact_adapter(modules[0].ref, setup)
    authority = stop_authority(replayed, setup, modules)
    assert authority == json.loads((drive / "STOP_AUTHORITY.json").read_bytes())
    assert authority["certificate"] == json.loads((anchor / "RESULT.json").read_bytes())["full_stop"]
    assert authority["certificate"]["admitted"]
    for tick in range(STOP):
        speed, yaw_rate = replayed.body()[3:]
        assert np.allclose(commands[tick][3:5], [speed, yaw_rate], atol=1e-12, rtol=0.)
        replayed.step(0., 0., False)

    (drive / "TRAJECTORY_AUDIT.json").write_text(json.dumps({
        "passed": True, "verified_stationary_native": STOP, "verified_sensor_packets": len(scans),
        "actor_motion_max_mocap_error_m": mocap_error, "public_strip_every_native_covers_actor": True,
        "reset_and_stop_authority_reconstructed": True, "actuator_max_error": replayed.maximum_ctrl_error,
        "minimum_actual_clearance_m": float(trace["clearance"].min()),
    }, indent=2) + "\n")


if __name__ == "__main__":
    audit(Path(sys.argv[1]), sys.argv[2])
