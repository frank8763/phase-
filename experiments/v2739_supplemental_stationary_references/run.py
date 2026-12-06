"""Build matched stationary tapes with the audited full-brake verifier."""
import gzip
import hashlib
import json
import os
import subprocess
import sys

import numpy as np

from dispatch import EXP, HERE, KEYS, OUT, PRIOR, ROOT, STOP, load


reference = load(EXP / "v2732_east_dynamic_stationary_reference/run.py", "phase_v2739_stationary_contract")
certificate_modules, authority = reference.certificate_modules, reference.authority


def main():
    label, stage = sys.argv[1:]
    key = label.replace("-", "_")
    assert key in KEYS and stage == "capture" and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    driver = load(EXP / "v2330_static_terminal_alignment/paired_drive.py")
    scene = load(EXP / "v2706_north_dynamic_native_zero/scene.py", "phase_v2739_stationary_scene")
    modules = certificate_modules()
    scope = PRIOR / key
    task, known, strip = (base.read(scope / name) for name in ("TASK.json", "PUBLIC_MAP.json", "PUBLIC_STRIP.json"))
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
            vehicle, changes = scene.make_vehicle(driver, drive, task, known)
            setup = base.read(vehicle.out / "SETUP.json")
            assert setup == base.read(anchor / "vehicle/SETUP.json")
            assert hashlib.sha256((vehicle.out / "scene_model.mjb").read_bytes()).hexdigest() == prior["model_sha256"]
            assert vehicle.count == vehicle.d.time == vehicle.bad == 0 and vehicle.min_clear >= .15
            assert len(changes) == prior["static_geometry_count"]
            with np.load(anchor / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as initial:
                assert np.array_equal(vehicle.initial, initial["state"])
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
            method = "SUPPLEMENTAL-DYNAMIC-PUBLIC-STRIP-STOP"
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
                "passed": True, "condition": key, "layout": task["layout_id"], "qualification": "admitted",
                "new_physical_steps": STOP, "minimum_actual_clearance_m": stats["minimum_actual_clearance_m"],
                "bad_contacts": 0, "terminal_speed_m_s": stats["final_translation_speed_m_s"], "full_stop": stop,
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
