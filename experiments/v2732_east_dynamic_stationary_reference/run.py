"""Execute the registered complete stationary brakes and exact replay."""
import gzip
import hashlib
import json
import os
import subprocess
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, HERE, KEYS, OUT, PRIOR, ROOT, STOP, load


def certificate_modules():
    dense = load(EXP / "v2390_dense_causal_prospective/run.py")
    fixed = load(EXP / "v2326_global_static_bound_allocator/run_fixed.py")
    steering = load(EXP / "v2531_heldout_dynamic_steering_gate/steering_certificate.py")
    guard = load(EXP / "v2305_crossing_brake/screen.py")
    from policy import motion_tracker

    return dense, fixed, steering, SimpleNamespace(GEOMETRY=guard, motion_tracker=motion_tracker)


def authority(vehicle, setup, modules, public_strip):
    dense, fixed, steering, geometry = modules
    public = {name: setup[name] for name in ("known", "limits", "slew_per_second", "actuator_ids", "dt")}
    gate = dense.ref.GATES["RP-CCR-AXIS"](public)
    shape = (steering.FORECAST + 1, 1, 2)
    forecast = {"lo": np.broadcast_to(public_strip["lo_xy"], shape),
                "hi": np.broadcast_to(public_strip["hi_xy"], shape), "tracked_at_s": 0.}
    root = fixed.live_origin(vehicle, 0.)
    stop, *_ = steering.evaluate(fixed.ProductionGate(public), root, (0., 0.), gate, geometry, forecast)
    assert stop["stop_native"] == STOP
    return {"root": root, "public_strip": public_strip, "certificate": stop}


def main():
    label, stage = sys.argv[1:]
    key = label.replace("-", "_")
    assert key in KEYS and stage == "capture"
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    driver = load(EXP / "v2330_static_terminal_alignment/paired_drive.py")
    scene = load(EXP / "v2706_north_dynamic_native_zero/scene.py", "phase_v2732_registered_scene")
    modules = certificate_modules()
    scope = PRIOR / key
    task, public_map, strip = (base.read(scope / name) for name in ("TASK.json", "PUBLIC_MAP.json", "PUBLIC_STRIP.json"))
    anchor = scope / "REFERENCE/drive"
    prior = base.read(anchor / "RESULT.json")
    drive = OUT / key / "REFERENCE/drive"
    with base.locks():
        source = base.read(OUT / "SOURCE_READBACK.json")
        for name, sha in source["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        drive.mkdir(parents=True)
        vehicle, finished = None, False
        try:
            vehicle, changes = scene.make_vehicle(driver, drive, task, public_map)
            setup = base.read(vehicle.out / "SETUP.json")
            assert setup == base.read(anchor / "vehicle/SETUP.json")
            assert hashlib.sha256((vehicle.out / "scene_model.mjb").read_bytes()).hexdigest() == prior["model_sha256"]
            assert vehicle.count == vehicle.d.time == vehicle.bad == 0 and vehicle.min_clear >= .15
            assert len(changes) == prior["static_geometry_count"]
            with np.load(anchor / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as original:
                assert np.array_equal(vehicle.initial, original["state"])
            with gzip.open(anchor / "vehicle/SENSORS.json.gz", "rt") as stream:
                first, = json.load(stream)
            observed = vehicle.scan()
            assert observed == first and hashlib.sha256(base.record.transport.encoded(observed)).hexdigest() == prior["initial_scan_sha256"]
            certificate = authority(vehicle, setup, modules, strip)
            stop = certificate["certificate"]
            driver.pilot.write(drive / "STOP_AUTHORITY.json", certificate)
            assert stop == prior["full_stop"] and stop["admitted"]

            for tick in range(STOP):
                if tick and tick % 5 == 0:
                    vehicle.scan()
                vehicle.step(0., 0., False)
            vehicle.scan()
            stats = vehicle.finish()
            finished = True
            assert stats["actual_native"] == stats["fully_recorded_native"] == stats["root_guard_native_count"] == STOP
            assert stats["bad_contacts"] == 0 and stats["minimum_actual_clearance_m"] >= .15
            from qualify_capability import replay_capability

            replay = replay_capability(vehicle)
            assert replay["passed"] and replay["replay_native"] == STOP and replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
            method = "EAST-PUBLIC-STRIP-STOP"
            driver.pilot.write(drive / "REPLAY.json", replay)
            driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "frozen_commit": source["commit"], "condition": key})
            driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
                "method": method, "normal_native": 0, "stop_native": STOP, "actual_native": STOP,
                "recorded_native": STOP, "bad_contacts": stats["bad_contacts"], "solver_calls": 0,
                "minimum_clearance_m": stats["minimum_actual_clearance_m"], "live_sensor_packets": len(vehicle.sensor_rows),
            })
            subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method], check=True)
            subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), key], check=True)
            driver.pilot.write(drive / "RESULT.json", {
                "passed": True, "condition": key, "qualification": "admitted", "new_physical_steps": STOP,
                "minimum_actual_clearance_m": stats["minimum_actual_clearance_m"], "bad_contacts": 0,
                "terminal_speed_m_s": stats["final_translation_speed_m_s"], "full_stop": stop,
                "model_sha256": setup["model_sha256"], "initial_scan_sha256": prior["initial_scan_sha256"],
                "new_formal_outcomes": 0,
            })
        except Exception as error:
            driver.pilot.write(drive / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                                "physical_steps": 0 if vehicle is None else vehicle.count})
            if vehicle is not None and not finished:
                vehicle.finish()
            raise


if __name__ == "__main__":
    main()
