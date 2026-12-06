"""Reconstruct stationarity, certificates, range packets and actor attribution."""
import gzip
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

from run import CHECKPOINTS, EXP, FLOOR, FORECAST, NORMAL, STOP, hold_gate, load


def first_streak(ticks, length=3):
    return next((tick for i, tick in enumerate(ticks[:-length+1])
                 if ticks[i+length-1] == tick + 5*(length-1)), None)


def sensor_audit(setup, traces, initial, packets, normal):
    # Raw scene returns and mocap are used only to check the saved measurements.
    sys.path[:0] = [str(EXP/"v733_early_low_translation_scan"),
        str(EXP.parent/"runtime/mk-mini/training/phase14_lidar_depth_nav/envs")]
    from policy import SCORER, motion_tracker
    from phase14_sensor_utils import get_lidar_features
    from sensor_model import corrupt

    known, actor = setup["known"], setup["actor"]
    rect = known["known_rectangles"]
    circles = known["known_circles"]
    returns, causal, jointly_attributed = [], [], []
    qpos, times, mocap = traces["qpos"], traces["time"], traces["mocap_pos"]
    expected_actor = np.asarray(actor["anchor_xy"]) + (
        actor["amplitude_m"] * np.sin(actor["omega_rad_s"]*times + actor["phase_rad"])
    )[:, None] * np.asarray(actor["axis_xy"])
    assert np.all(abs(expected_actor-mocap[:, actor["mocap_id"], :2]) <= 1e-8)
    for packet in packets:
        tick = packet["native_tick"]
        q = qpos[tick-1] if tick else initial[1:1+qpos.shape[1]]
        yaw = math.atan2(2*(q[3]*q[6]+q[4]*q[5]), 1-2*(q[5]**2+q[6]**2))
        assert np.array_equal(packet["xy"], q[:2]) and packet["yaw"] == float(np.float32(yaw))
        assert packet["time"] == (times[tick-1] if tick else initial[0])
        xy = mocap[tick-1, actor["mocap_id"], :2] if tick else (
            np.asarray(actor["anchor_xy"]) + np.asarray(actor["axis_xy"]) *
            actor["amplitude_m"]*math.sin(actor["phase_rad"]))
        sensor = SimpleNamespace(robot_xy=np.asarray(q[:2], np.float32),
            robot_yaw=packet["yaw"], map_min=-5., map_max=5.,
            rect_obstacles=np.asarray(rect, np.float32),
            circle_obstacles=np.asarray([*circles, [*xy, actor["radius_m"]]], np.float32))
        raw = get_lidar_features(sensor, num_rays=32, max_range=3.)
        values = corrupt(raw, setup["seed"], setup["noise"]["lidar_call"]+tick//5, "lidar", 3.)*3
        assert np.array_equal(raw, packet["raw_lidar"]) and np.array_equal(values, packet["ranges"]), tick
        if tick > normal:
            continue
        sensor.circle_obstacles = np.asarray(circles, np.float32)
        known_only = get_lidar_features(sensor, num_rays=32, max_range=3.)*3
        visible = (raw*3 < known_only-1e-5) & (values < 2.94)
        if visible.any():
            returns.append(tick)
        rays = SCORER.measured_rays(packet)
        constraints = motion_tracker.capsule_constraints
        if constraints(rays, rect, circles)[2]:
            causal.append(tick)
        ray_mask = (values > .05) & (values < 2.94 - 1e-5)
        if (visible & ray_mask).any() and constraints(rays[visible[ray_mask]], rect, circles)[2]:
            jointly_attributed.append(tick)
    return {
        "verified_sensor_packets": len(packets),
        "first_actor_return_native": returns[0] if returns else None,
        "first_three_actor_frames_native": first_streak(returns),
        "first_three_causal_unknown_frames_native": first_streak(causal),
        "first_three_actor_attributed_causal_frames_native": first_streak(jointly_attributed),
        "actor_return_frames": len(returns), "causal_unknown_frames": len(causal),
        "actor_attributed_causal_frames": len(jointly_attributed),
    }


def audit(output):
    source = output/"vehicle"
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    dense = load(EXP/"v2390_dense_causal_prospective/run.py")
    saved = load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    roots = load(EXP/"v2315_adaptive_crossing/audit.py")
    setup, commands = (base.read(source/name) for name in ("SETUP.json", "BODY_COMMANDS.json"))
    summary = base.read(output/"CAPABILITY_SUMMARY.json")
    normal, actual = summary["normal_native"], summary["actual_native"]
    assert normal in CHECKPOINTS and len(commands) == actual == normal+STOP
    with gzip.open(source/"SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    assert [p["native_tick"] for p in packets] == list(range(0, actual+1, 5))
    with np.load(source/"NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
        source/"INITIAL_STATE.npz", allow_pickle=False,
    ) as initial:
        traces = dict(data)
        state = initial["state"]
    vehicle = saved.SavedVehicle(traces, state, packets, commands, setup)
    vehicle.adapter = exact.exact_adapter(dense.ref, setup)
    gate, strip = hold_gate(dense, setup)
    assert float(traces["clearance"].min()) >= .15-1e-8
    assert float(traces["self_margin"].min()) >= -1e-10
    nv = traces["qvel"][-50:]
    assert np.linalg.norm(nv[:,:2], axis=1).max() <= .03 and abs(nv[:,5]).max() <= .03
    rows = [json.loads(line) for line in (output/"STATIONARY_CERTIFICATES.jsonl").read_text().splitlines()]
    assert [r["tick"] for r in rows] == list(CHECKPOINTS[:CHECKPOINTS.index(normal)+2])
    admitted = []
    for row in rows:
        tick = row["tick"]
        while vehicle.count < tick:
            vehicle.step(0., 0., False)
        origin = roots.physical_origin(vehicle.d.qpos, vehicle.d.qvel, vehicle.adapter)
        certificate, poses = gate.try_pulse(origin, 0, strip)
        assert certificate == row["certificate"] and certificate["required_raw_m"] == FLOOR
        assert len(poses) == FORECAST+1
        if certificate["admitted"]:
            admitted.append((tick, certificate, poses))
    assert admitted[-1][0] == normal
    min_reserve = float("inf")
    q = traces["qpos"]
    angles = np.arctan2(2*(q[:,3]*q[:,6]+q[:,4]*q[:,5]), 1-2*(q[:,5]**2+q[:,6]**2))
    for i, (start, cert, poses) in enumerate(admitted):
        end = admitted[i+1][0] if i+1 < len(admitted) else actual
        assert 0 < end-start <= STOP
        saved_poses = poses[1:end-start+1]
        dyaw = saved_poses[:,2]-angles[start:end]
        deviation = np.linalg.norm(saved_poses[:,:2]-q[start:end,:2], axis=1)
        deviation += math.hypot(.44, .375)*abs(np.arctan2(np.sin(dyaw), np.cos(dyaw)))
        reserve = cert["minimum_raw_m"]-.15-float(deviation.max())
        assert reserve >= 0
        min_reserve = min(min_reserve, reserve)
    while vehicle.count < actual:
        vehicle.step(0., 0., False)
    return {
        "passed": True, "physical_steps": actual, "full_stop_steps": STOP, "matched_certificates": len(rows),
        "actuator_reconstruction_maximum_error": vehicle.maximum_ctrl_error,
        "minimum_realized_stop_reserve_m": min_reserve,
        "vehicle_total_drift_m": float(np.linalg.norm(q[-1,:2]-state[1:3])),
        "departure_drift_m": float(np.linalg.norm(q[normal-1,:2]-state[1:3])) if normal else 0.,
        **sensor_audit(setup, traces, state, packets, normal),
    }


if __name__ == "__main__":
    output = Path(sys.argv[1])
    assert len(sys.argv) == 2
    report = audit(output)
    (output/"TRAJECTORY_AUDIT.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
