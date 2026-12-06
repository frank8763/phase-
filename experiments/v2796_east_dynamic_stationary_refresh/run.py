"""Reproduce the certified east stop, refresh observations and screen the endpoint."""
import hashlib
import importlib.util
import os
import subprocess
import sys

import numpy as np

from dispatch import ANCHOR, EXP, HERE, OUT, PRIOR_SCREEN, ROOT, START, STOP, load


def scoped(path, name):
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(path / "dispatch.py", name + "_inputs")
        return load(path / "run.py", name)
    finally:
        sys.modules["dispatch"] = previous


def comparison():
    return scoped(EXP / "v2734_east_dynamic_paired_transfer", "east_refresh_frozen_comparison")


authority = scoped(EXP / "v2761_north_positive_causal_refresh", "east_refresh_stationary_authority").authority


def refresh(base, manifest):
    pair = comparison()
    static, capture, worker, environment = pair.modules()
    import policy

    driver = environment[0]
    old = base.read(ANCHOR / "RESULT.json")
    task_path = pair.ZERO / old["phase"] / "TASK.json"
    task, known = base.read(task_path), base.read(task_path.with_name("PUBLIC_MAP.json"))
    scene = load(EXP / "v2706_north_dynamic_native_zero/scene.py", "east_refresh_scene")
    drive = OUT / "drive"
    drive.mkdir()
    vehicle, stats = None, None
    try:
        vehicle, _ = scene.make_vehicle(driver, drive, task, known)
        setup = base.read(vehicle.out / "SETUP.json")
        assert setup == base.read(ANCHOR / "vehicle/SETUP.json") and setup["actor"]["axis_xy"] == [0., 1.]
        pair.reference.reproduce(vehicle, ANCHOR, START, worker.committed.reference)
        assert pair.stopped(vehicle)
        packet, mode, proof, _ = authority(vehicle, setup, capture, worker, environment, policy)
        before = base.read(PRIOR_SCREEN / "drive/RESULT.json")["roots"]["positive-rp-ccr"]
        assert mode == "periodic_history" and proof == before["standalone_brakes"][mode]
        assert proof["admitted"] and proof["predicted_steps"] == STOP
        assert capture.identity(packet) == before["observation_sha256"]
        driver.pilot.write(drive / "REFRESH_AUTHORITY.json", {"proof": proof, "forecast_mode": mode,
                           "observation_sha256": capture.identity(packet), "start_native": START, "end_native": START + STOP})
        worker.committed.advance(vehicle, np.zeros((STOP, 2)))
        assert vehicle.count == START + STOP and pair.stopped(vehicle)
        stats = vehicle.finish()
        assert stats["fully_recorded_native"] == stats["root_guard_native_count"] == START + STOP
        assert stats["bad_contacts"] == 0 and stats["minimum_actual_clearance_m"] >= .15
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == START + STOP
        assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        method = "EAST-POSITIVE-STATIONARY-REFRESH"
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True,
                           "commit": base.read(OUT / "SOURCE_READBACK.json")["commit"]})
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": method, "normal_native": START, "stop_native": STOP,
            "actual_native": START + STOP, "recorded_native": START + STOP, "solver_calls": 0,
            "bad_contacts": 0, "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            "live_sensor_packets": len(vehicle.sensor_rows),
        })
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive)], check=True)
        distance, heading = worker.committed.reference.distance(vehicle, task)
        driver.pilot.write(drive / "RESULT.json", {"passed": True, "phase": old["phase"], "stop_native": STOP,
                           "physical_steps": START + STOP, "new_stationary_steps": STOP, "new_forward_steps": 0,
                           "terminal_distance_m": distance, "heading_error_rad": heading,
                           "terminal_speed_m_s": stats["final_translation_speed_m_s"], "bad_contacts": 0,
                           "minimum_clearance_m": stats["minimum_actual_clearance_m"], "replay_error": 0.})

        planner = driver.OLD / "rpccr_planner.py"
        assert hashlib.sha256(planner.read_bytes()).hexdigest() == manifest[str(planner.relative_to(ROOT))]
        assert importlib.util.find_spec("rpccr_planner").origin == str(planner)
        screen = scoped(EXP / "v2758_pilot_positive_stopped_root_screen", "east_refreshed_native_screen")
        screen.PILOT, screen.OUT = OUT, OUT
        options = screen.screen(base, pair, static, capture, worker, environment, policy, manifest, "")
        driver.pilot.write(drive / "METHOD_SCREEN.json", {"root": options, "new_proposal_calls": options["new_proposal_calls"],
                            "new_vehicle_steps_after_refresh": 0})
    except Exception as error:
        if vehicle is not None and stats is None:
            vehicle.finish()
        base.record.save(drive / "FAILURE.json", base.record.transport.encoded({
            "error": f"{type(error).__name__}: {error}", "physical_steps": 0 if vehicle is None else vehicle.count,
        }))
        raise


if __name__ == "__main__":
    assert sys.argv[1:] == ["stationary", "capture"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, digest in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        sys.path.insert(1, str(EXP / "v2281_strong_common_comparison"))
        refresh(base, manifest)
