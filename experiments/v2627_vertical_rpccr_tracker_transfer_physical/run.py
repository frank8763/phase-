"""Capture one phase with the verified V2623 tracking executor."""
import hashlib
import os
import subprocess
import sys

import numpy as np

from dispatch import EXP, GEOMETRY, HERE, METHOD, OUT, PARENT, ROOT, ROOTS, STOP, load
from engine import engine


def capture(drive, phase, runner, modules):
    driver = modules[0]
    worker = runner.worker
    refuge = worker.prefix.refuge_for(phase)
    folder = PARENT / f"{phase}-rp-ccr/drive/vehicle"
    setup = runner.read(folder / "SETUP.json")
    common = runner.common.physical
    entry = common.PRIOR / common.scope_for(phase)
    task, known = (runner.read(entry / name) for name in ("TASK.json", "PUBLIC_MAP.json"))
    target = runner.read(GEOMETRY / "drive/RESULT.json")["phases"][phase]["forward_search"]["task"]
    assert task["goal_xy"] == target["goal_xy"] and task["goal_yaw"] == target["goal_yaw"]
    previous = sys.modules["dispatch"]
    sys.modules["dispatch"] = common
    try:
        scene = load(EXP / "v2522_heldout_dynamic_zero_admission/run.py", "phase_v2627_bound_scene")
    finally:
        sys.modules["dispatch"] = previous
    commands = runner.read(folder / "BODY_COMMANDS.json")
    prefix = ROOTS[phase]
    assert len(commands) == prefix
    vehicle = None
    stats = None
    try:
        vehicle, _ = scene.make_vehicle(driver, drive, task, known)
        assert runner.read(vehicle.out / "SETUP.json") == setup
        with np.load(folder / "INITIAL_STATE.npz", allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial, initial["state"])
        runner.reproduce(vehicle, commands)
        refuge.match_prefix(vehicle, folder, prefix)
        assert [row[1:] for row in vehicle.commands] == [row[1:] for row in commands]
        outcome = runner.execute(vehicle, setup, modules, drive / "TRACKING_BLOCKS.jsonl")
        stats = vehicle.finish()
        steps = prefix + outcome["motion_native"] + STOP
        assert steps == stats["fully_recorded_native"] == stats["root_guard_native_count"]

        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == steps
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True})
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": METHOD, "actual_native": steps, "recorded_native": steps, "stop_native": STOP,
            "normal_native": steps - STOP, "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "solver_calls": 0,
            "live_sensor_packets": len(vehicle.sensor_rows)})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), METHOD], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), phase], check=True)

        distance, heading = refuge.reference.distance(vehicle, task)
        speed = stats["final_translation_speed_m_s"]
        if distance <= .45 and heading <= .15 and speed <= .03 and outcome["classification"] != "technical_censor":
            outcome["classification"] = "strict_arrival"
        driver.pilot.write(drive / "RESULT.json", {
            **outcome, "phase": phase, "passed": True, "physical_steps": steps, "matched_prefix_native": prefix,
            "terminal_distance_m": distance, "terminal_heading_error_rad": heading, "terminal_speed_m_s": speed,
            "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"], "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "new_formal_assignments": 0})
    except Exception as error:
        if vehicle is not None and stats is None:
            vehicle.finish()
        driver.pilot.write(drive / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                           "physical_steps": None if vehicle is None else vehicle.count})
        raise


def main():
    phase, stage = sys.argv[1:]
    assert phase in ROOTS and stage == "capture"
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for path, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        runner = engine(phase)
        sys.modules["dispatch"] = runner.common.physical
        modules = runner.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        drive = OUT / phase / "drive"
        drive.mkdir()
        capture(drive, phase, runner, modules)


if __name__ == "__main__":
    main()
