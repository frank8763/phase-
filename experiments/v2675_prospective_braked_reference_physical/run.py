"""Execute a signed reference under the frozen block-and-brake runner."""
import gzip
import hashlib
import json
import os
import subprocess
import sys

import numpy as np

from dispatch import EXP, HERE, OUT, QUALIFICATION, ROOT, load


def bind(key, filename, name):
    source = EXP / "v2637_staggered_signed_reference_physical"
    config = load(source / "dispatch.py", f"{name}_inputs")
    config.SCOPE = QUALIFICATION / key / "REFERENCE/drive"
    config.SCREEN = QUALIFICATION / key / "PREDICTION"
    config.OUT = OUT
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = config
        return load(source / filename, name)
    finally:
        sys.modules["dispatch"] = previous


def capture(base, drive, runner, modules, key):
    driver = modules[0]
    scope = QUALIFICATION / key
    task = base.read(scope / "TASK.json")
    folder = scope / "REFERENCE/drive/vehicle"
    sys.path.insert(0, str(EXP / "v2513_heldout_map_native_admission"))
    from scene import create_vehicle

    vehicle = None
    stats = None
    method = f"PROSPECTIVE-STATIC-REFERENCE-{key.upper()}"
    try:
        vehicle = create_vehicle(driver, drive, task, scope / "PUBLIC_MAP.json")
        setup = base.read(vehicle.out / "SETUP.json")
        assert setup == base.read(folder / "SETUP.json") and setup["actor"] is None
        with np.load(folder / "INITIAL_STATE.npz", allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial, initial["state"])
        with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
            first, = json.load(stream)
            assert runner.committed.reference.scan(vehicle) == first
        outcome = runner.execute(vehicle, setup, modules, drive / "SIGNED_BLOCKS.jsonl")
        stats = vehicle.finish()
        steps = outcome["physical_steps"]
        assert 2200 <= steps <= runner.CAP
        assert steps == stats["fully_recorded_native"] == stats["root_guard_native_count"]
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == steps
        assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "layout": key,
                           "frozen_commit": base.read(OUT / "SOURCE_READBACK.json")["commit"]})
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": method, "actual_native": steps, "recorded_native": steps, "stop_native": runner.STOP,
            "normal_native": outcome["motion_native"], "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "solver_calls": 0,
            "live_sensor_packets": len(vehicle.sensor_rows)})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), key], check=True)
        distance, heading = runner.pose(vehicle, task["goal_xy"], task["goal_yaw"])
        speed = stats["final_translation_speed_m_s"]
        if outcome["termination"] == "schedule_complete" and distance <= .45 and heading <= .15 and speed <= .03:
            outcome["classification"] = "strict_arrival"
        driver.pilot.write(drive / "RESULT.json", {**outcome, "passed": True, "layout": key,
                           "terminal_distance_m": distance, "terminal_heading_rad": heading, "terminal_speed_m_s": speed,
                           "minimum_clearance_m": stats["minimum_actual_clearance_m"], "bad_contacts": stats["bad_contacts"],
                           "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"], "new_formal_assignments": 0})
    except Exception as error:
        if vehicle is not None and stats is None:
            vehicle.finish()
        driver.pilot.write(drive / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                           "physical_steps": None if vehicle is None else vehicle.count})
        raise


def main():
    label, operation = sys.argv[1:]
    key = label.replace("-", "_")
    assert operation == "capture" and os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py", "phase_v2675_common_boundary")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        runner = bind(key, "run.py", "phase_v2675_signed_capture")
        sys.modules["dispatch"] = runner.common.physical
        modules = runner.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        drive = OUT / key / "drive"
        drive.mkdir(parents=True)
        capture(base, drive, runner, modules, key)


if __name__ == "__main__":
    main()
