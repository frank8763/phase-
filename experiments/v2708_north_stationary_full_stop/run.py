"""Certify and record a complete stationary brake from the original reset."""
import gzip
import hashlib
import json
import os
import subprocess
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, HERE, KEYS, OUT, PRIOR, ROOT, STOP, STRIP, load


def certificate_modules():
    dense = load(EXP / "v2390_dense_causal_prospective/run.py")
    fixed = load(EXP / "v2326_global_static_bound_allocator/run_fixed.py")
    steering = load(EXP / "v2531_heldout_dynamic_steering_gate/steering_certificate.py")
    axis = load(EXP / "v2547_vertical_dynamic_native_zero/horizontal_axis.py")
    guard = load(EXP / "v2305_crossing_brake/screen.py")
    from policy import motion_tracker

    return dense, fixed, steering, axis, SimpleNamespace(GEOMETRY=guard, motion_tracker=motion_tracker)


def stop_authority(vehicle, setup, modules):
    dense, fixed, steering, axis, geometry = modules
    public = {name: setup[name] for name in ("known", "limits", "slew_per_second", "actuator_ids", "dt")}
    gate = axis.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    shape = (steering.FORECAST + 1, 1, 2)
    strip = {"lo": np.broadcast_to([-5., STRIP[0]], shape),
             "hi": np.broadcast_to([5., STRIP[1]], shape), "tracked_at_s": 0.}
    root = fixed.live_origin(vehicle, 0.)
    stop, *_ = steering.evaluate(fixed.ProductionGate(public), root, (0., 0.), gate, geometry, strip)
    assert stop["stop_native"] == STOP
    return {"root": root, "public_strip_y_m": list(STRIP), "certificate": stop}


def run(base, key, drive, proof):
    driver = load(EXP / "v2330_static_terminal_alignment/paired_drive.py")
    scene = load(EXP / PRIOR.name / "scene.py", "phase_v2708_registered_north_scene")
    modules = certificate_modules()
    scope = PRIOR / key
    task, public_map = (base.read(scope / name) for name in ("TASK.json", "PUBLIC_MAP.json"))
    anchor = scope / "REFERENCE/drive"
    prior = base.read(anchor / "RESULT.json")
    vehicle, stats = None, None
    try:
        vehicle, changes = scene.make_vehicle(driver, drive, task, public_map)
        setup = base.read(vehicle.out / "SETUP.json")
        assert setup == base.read(anchor / "vehicle/SETUP.json")
        assert setup["model_sha256"] == prior["model_sha256"]
        assert hashlib.sha256((vehicle.out / "scene_model.mjb").read_bytes()).hexdigest() == prior["model_sha256"]
        assert vehicle.count == vehicle.d.time == vehicle.bad == 0 and vehicle.min_clear >= .15
        assert len(changes) == prior["static_geometry_count"]
        with np.load(anchor / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial, initial["state"])
        with gzip.open(anchor / "vehicle/SENSORS.json.gz", "rt") as stream:
            first, = json.load(stream)
        observed = vehicle.scan()
        assert observed == first
        assert hashlib.sha256(base.record.transport.encoded(observed)).hexdigest() == prior["initial_scan_sha256"]
        authority = stop_authority(vehicle, setup, modules)
        stop = authority["certificate"]
        driver.pilot.write(drive / "STOP_AUTHORITY.json", authority)
        if not stop["admitted"]:
            driver.pilot.write(drive / "RESULT.json", {
                "condition": key, "qualification": "safety_refusal", "passed": False,
                "full_stop": stop, "new_physical_steps": 0, "new_formal_outcomes": 0,
            })
            return
        assert stop == prior["full_stop"]
        for tick in range(STOP):
            if tick and tick % 5 == 0:
                vehicle.scan()
            vehicle.step(0., 0., False)
        vehicle.scan()
        stats = vehicle.finish()
        assert stats["actual_native"] == stats["fully_recorded_native"] == stats["root_guard_native_count"] == STOP
        assert stats["bad_contacts"] == 0 and stats["minimum_actual_clearance_m"] >= .15
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == STOP
        assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        method = "NORTH-PUBLIC-STRIP-STOP"
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {
            "remote_source_barrier": True, "frozen_commit": proof["commit"], "condition": key,
        })
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": method, "normal_native": 0, "stop_native": STOP,
            "actual_native": stats["actual_native"], "recorded_native": stats["fully_recorded_native"],
            "bad_contacts": stats["bad_contacts"], "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": 0,
        })
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit_stop.py"), str(drive), key], check=True)
        driver.pilot.write(drive / "RESULT.json", {
            "condition": key, "qualification": "admitted", "passed": True,
            "initial_actual_clearance_m": prior["initial_actual_clearance_m"],
            "minimum_actual_clearance_m": stats["minimum_actual_clearance_m"],
            "terminal_speed_m_s": stats["final_translation_speed_m_s"], "bad_contacts": stats["bad_contacts"],
            "model_sha256": setup["model_sha256"], "initial_scan_sha256": prior["initial_scan_sha256"],
            "full_stop": stop, "new_physical_steps": STOP, "new_formal_outcomes": 0,
        })
    except Exception as error:
        driver.pilot.write(drive / "FAILURE.json", {
            "error": f"{type(error).__name__}: {error}", "physical_steps": 0 if vehicle is None else vehicle.count,
        })
        if vehicle is not None and stats is None:
            vehicle.finish()
        raise


def main():
    label, stage = sys.argv[1:]
    key = label.replace("-", "_")
    assert key in KEYS and stage == "measure"
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        proof = base.read(OUT / "SOURCE_READBACK.json")
        for name, sha in proof["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        drive = OUT / key / "REFERENCE/drive"
        drive.mkdir(parents=True)
        run(base, key, drive, proof)


if __name__ == "__main__":
    main()
