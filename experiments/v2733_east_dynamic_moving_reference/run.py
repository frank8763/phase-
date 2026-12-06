"""Execute the registered common tape with measured-root causal admission."""
import gzip
import hashlib
import json
import math
import os
import subprocess
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, HERE, KEYS, OUT, PRIOR, REQUESTS, ROOT, TRACE, load


steer = load(EXP / "v2531_heldout_dynamic_steering_gate/steering_certificate.py")
WAIT, CAP, STOP = 2200, 12290, steer.STOP
HOLD = (0, 1000, 2000, WAIT)


def modules():
    driver = load(EXP / "v2330_static_terminal_alignment/paired_drive.py")
    dense = load(EXP / "v2390_dense_causal_prospective/run.py")
    fixed = load(EXP / "v2326_global_static_bound_allocator/run_fixed.py")
    guard = load(EXP / "v2305_crossing_brake/screen.py")
    from policy import motion_tracker

    return driver, dense, fixed, SimpleNamespace(GEOMETRY=guard, motion_tracker=motion_tracker)


def scan(vehicle):
    rows = vehicle.sensor_rows
    return rows[-1] if rows and rows[-1]["native_tick"] == vehicle.count else vehicle.scan()


def advance(vehicle, end, command):
    while vehicle.count < end:
        if vehicle.count % steer.PREFIX == 0:
            scan(vehicle)
        vehicle.step(*command, False)


def distance(vehicle, task):
    x, y, yaw, *_ = vehicle.body()
    return math.dist((x, y), task["goal_xy"]), abs(math.remainder(yaw - task["goal_yaw"], math.tau))


def execute(vehicle, setup, task, driver, dense, fixed, geometry, output, entry, callback=None, matched_prefix=None):
    public = {key: setup[key] for key in ("known", "actuator_ids", "limits", "slew_per_second", "dt")}
    gate = dense.ref.GATES["RP-CCR-AXIS"](public)
    predictor = fixed.ProductionGate(public)
    shape = (steer.FORECAST + 1, 1, 2)
    lo = np.broadcast_to(entry["public_strip"]["lo_xy"], shape)
    hi = np.broadcast_to(entry["public_strip"]["hi_xy"], shape)
    fallback = None
    reason, fault = "MOVING_HORIZON", None
    requests = np.asarray(json.loads(REQUESTS.read_bytes()))
    assert requests.shape == (CAP + STOP, 2) and np.all(requests[-STOP:] == 0.)
    blocks = requests[:CAP].reshape(-1, steer.PREFIX, 2)
    assert np.all(blocks == blocks[:, :1, :]) and np.all(blocks[:, :, 0] > 0.)
    seen = 0

    def certify(tick, command, forecast):
        stamp = scan(vehicle)["time"]
        if forecast is None:
            forecast = {"lo": lo, "hi": hi, "tracked_at_s": stamp}
        proof, _, _, poses, _ = steer.evaluate(predictor, fixed.live_origin(vehicle, stamp), command, gate, geometry, forecast)
        lower = min(proof[key] for key in ("static_motion_m", "static_stop_m", "actor_motion_m", "actor_stop_m"))
        return proof, (tick, poses, forecast, lower)

    with output.open("x", buffering=1) as stream:
        def emit(row):
            stream.write(json.dumps(row, allow_nan=False) + "\n")

        for index, tick in enumerate(HOLD):
            assert tick == vehicle.count
            proof, cert = certify(tick, (0., 0.), None)
            if tick == 0:
                assert proof == entry["full_stop"]
            emit({"tick": tick, "kind": "WAIT", "proof": proof})
            if not proof["admitted"]:
                reason = "PUBLIC_HOLD_REFUSED"
                break
            fallback = (cert, tick)
            if tick < WAIT:
                end = HOLD[index + 1]
                if callback is not None:
                    callback(tick, end, cert)
                advance(vehicle, end, (0., 0.))
        if reason != "PUBLIC_HOLD_REFUSED":
            if matched_prefix is not None:
                matched_prefix(vehicle)
            while vehicle.count < WAIT + CAP:
                tick = vehicle.count
                scan(vehicle)
                remaining, heading = distance(vehicle, task)
                if remaining <= task["pose_stop_radius_m"] and heading <= .15:
                    reason = "POSE_STOP_TRIGGER"
                    break
                try:
                    for packet in vehicle.sensor_rows[seen:]:
                        gate.observe({key: packet[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")})
                    seen = len(vehicle.sensor_rows)
                    forecast = gate.bundle()
                    v, w = map(float, requests[tick - WAIT])
                    proof, cert = certify(tick, (v, w), forecast)
                except (ValueError, RuntimeError, AssertionError) as error:
                    fault = f"{type(error).__name__}: {error}"
                    reason = "FORECAST_OR_PREDICTOR_FAULT"
                    break
                emit({"tick": tick, "kind": "MOVE", "outer": "causal" if forecast is not None else "public_strip", "proof": proof})
                if not proof["admitted"]:
                    reason = "MOTION_CERTIFICATE_REFUSED"
                    break
                end = tick + steer.PREFIX
                fallback = (cert, end)
                if callback is not None:
                    callback(tick, end, cert)
                advance(vehicle, end, (v, w))
        assert fallback is not None
        cert, normal = fallback
        end = normal + STOP
        assert vehicle.count < end
        if callback is not None:
            callback(vehicle.count, end, cert)
        emit({"normal_native": normal, "stop_end": end, "reason": reason, "fault": fault})
        advance(vehicle, end, (0., 0.))
        scan(vehicle)
    return normal, reason, fault


def verify_prefix(vehicle, source):
    with np.load(source / "NATIVE_TRACE.npz", allow_pickle=False) as original:
        for name in ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat", "time"):
            assert np.array_equal(np.asarray([row[name] for row in vehicle.rows[:WAIT]]), original[name]), name
    with gzip.open(source / "SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
        assert len(packets) == WAIT // 5 + 1 and vehicle.sensor_rows[:len(packets)] == packets
    with gzip.open(source / "CONTACTS.json.gz", "rt") as stream:
        assert json.loads(json.dumps(vehicle.contacts[:WAIT + 1])) == json.load(stream)


def main():
    label, stage = sys.argv[1:]
    key = label.replace("-", "_")
    assert key in KEYS and stage == "capture"
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    scene = load(EXP / "v2706_north_dynamic_native_zero/scene.py", "phase_v2733_registered_scene")
    driver, dense, fixed, geometry = modules()
    slot, entry = PRIOR / key, TRACE[key]
    task, known = (base.read(slot / name) for name in ("TASK.json", "PUBLIC_MAP.json"))
    public_task = {name: task[name] for name in ("goal_xy", "goal_yaw", "pose_stop_radius_m")}
    outcome = base.read(slot / "REFERENCE/drive/RESULT.json")
    drive = OUT / key / "drive"
    with base.locks():
        source = base.read(OUT / "SOURCE_READBACK.json")
        for name, sha in source["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        drive.mkdir(parents=True)
        vehicle, finished = None, False
        try:
            vehicle, _ = scene.make_vehicle(driver, drive, task, known)
            setup = base.read(vehicle.out / "SETUP.json")
            assert setup == base.read(entry / "vehicle/SETUP.json")
            with np.load(entry / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as original:
                assert np.array_equal(vehicle.initial, original["state"])
            with gzip.open(entry / "vehicle/SENSORS.json.gz", "rt") as stream:
                assert scan(vehicle) == json.load(stream)[0]
            normal, reason, fault = execute(vehicle, setup, public_task, driver, dense, fixed, geometry,
                                            drive / "REFERENCE_CERTIFICATES.jsonl", outcome,
                                            matched_prefix=lambda actual: verify_prefix(actual, entry / "vehicle"))
            verify_prefix(vehicle, entry / "vehicle")
            stats = vehicle.finish()
            finished = True
            assert normal + STOP == stats["fully_recorded_native"] == stats["root_guard_native_count"]
            from qualify_capability import replay_capability

            replay = replay_capability(vehicle)
            assert replay["passed"] and replay["replay_native"] == normal + STOP and replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
            method = "EAST-DYNAMIC-REFERENCE"
            driver.pilot.write(drive / "REPLAY.json", replay)
            driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "frozen_commit": source["commit"]})
            driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
                "method": method, "normal_native": normal, "stop_native": STOP, "actual_native": stats["actual_native"],
                "recorded_native": stats["fully_recorded_native"], "bad_contacts": stats["bad_contacts"],
                "minimum_clearance_m": stats["minimum_actual_clearance_m"], "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": 0,
            })
            subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method], check=True)
            subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), key], check=True)
            end, heading = distance(vehicle, public_task)
            arrived = end <= .45 and heading <= .15 and stats["final_translation_speed_m_s"] <= .03
            classification = ("technical_censor" if fault else "strict_arrival" if arrived else
                              "safety_refusal" if "REFUSED" in reason else "other_nonarrival")
            driver.pilot.write(drive / "RESULT.json", {
                "passed": True, "classification": classification, "termination": reason, "physical_steps": normal + STOP,
                "movement_native": max(0, normal - WAIT), "matched_physical_stop_history": WAIT, "stop_native": STOP,
                "terminal_distance_m": end, "heading_error_rad": heading, "minimum_clearance_m": stats["minimum_actual_clearance_m"],
                "bad_contacts": stats["bad_contacts"], "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"],
            })
        except Exception as error:
            driver.pilot.write(drive / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                                "physical_steps": 0 if vehicle is None else vehicle.count})
            if vehicle is not None and not finished:
                vehicle.finish()
            raise


if __name__ == "__main__":
    main()
