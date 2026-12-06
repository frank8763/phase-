"""Capture one native method with the same zero state and protected execution."""
import gzip
import hashlib
import json
import os
import subprocess
import sys

import numpy as np

from dispatch import EXP, HERE, KEY, METHODS, OUT, QUALIFICATION, ROOT, load
from static_policy import STOP, capture_policy, execute, frozen_reference, live_query, observation_hash


def capture(base, runner, modules, method, drive, manifest):
    driver = modules[0]
    evidence = capture_policy()
    scope = QUALIFICATION / KEY
    pose = base.read(scope / "TASK.json")
    folder = scope / "REFERENCE/drive/vehicle"
    sys.path.insert(0, str(EXP / "v2513_heldout_map_native_admission"))
    from scene import create_vehicle

    vehicle = None
    stats = None
    calls = 0
    try:
        vehicle = create_vehicle(driver, drive, pose, scope / "PUBLIC_MAP.json")
        setup = base.read(vehicle.out / "SETUP.json")
        assert setup == base.read(folder / "SETUP.json") and setup["actor"] is None
        with np.load(folder / "INITIAL_STATE.npz", allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial, initial["state"])
        with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
            first, = json.load(stream)
            assert runner.committed.reference.scan(vehicle) == first
        solve = live_query(driver, modules[2], method, runner.worker.public_setup(setup), manifest, drive / "SOLVER")
        with (drive / "NATIVE_REPLIES.jsonl").open("x", buffering=1) as stream:
            def query(vehicle, packet, route, attempt):
                nonlocal calls
                response = solve(vehicle, packet, route)
                evidence.write(stream, {"native": vehicle.count, "attempt": attempt, "route_index": route["cursor"],
                                        "observation_sha256": observation_hash(packet), "response": response})
                calls += 1
                return response

            outcome = execute(runner, evidence, vehicle, setup, modules, drive / "SIGNED_BLOCKS.jsonl", method, query)
        stats = vehicle.finish()
        steps = outcome["physical_steps"]
        assert steps == stats["fully_recorded_native"] == stats["root_guard_native_count"]
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == steps
        assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "layout": KEY})
        method_id = f"PROSPECTIVE-STATIC-{method}"
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": method_id, "actual_native": steps, "recorded_native": steps, "stop_native": STOP,
            "normal_native": outcome["motion_native"], "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "solver_calls": calls,
            "live_sensor_packets": len(vehicle.sensor_rows)})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method_id], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), method], check=True)
        distance, heading = runner.pose(vehicle, pose["goal_xy"], pose["goal_yaw"])
        speed = stats["final_translation_speed_m_s"]
        if distance <= .45 and heading <= .15 and speed <= .03 and outcome["classification"] != "technical_censor":
            outcome["classification"] = "strict_arrival"
        driver.pilot.write(drive / "RESULT.json", {**outcome, "passed": True, "method": method, "layout": KEY,
                           "terminal_distance_m": distance, "terminal_heading_rad": heading, "terminal_speed_m_s": speed,
                           "minimum_clearance_m": stats["minimum_actual_clearance_m"], "bad_contacts": stats["bad_contacts"],
                           "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"], "solver_calls": calls})
    except Exception as error:
        if vehicle is not None and stats is None:
            vehicle.finish()
        driver.pilot.write(drive / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                           "physical_steps": None if vehicle is None else vehicle.count})
        raise


def main():
    label, operation = sys.argv[1:]
    method = next(method for method in METHODS if method.lower() == label)
    assert operation == "capture" and os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py", "phase_v2678_common_boundary")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, sha in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        runner = frozen_reference("run.py", "phase_v2678_signed_helpers")
        sys.modules["dispatch"] = runner.common.physical
        modules = runner.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        drive = OUT / label / "drive"
        drive.mkdir(parents=True)
        capture(base, runner, modules, method, drive, manifest)


if __name__ == "__main__":
    main()
