"""Reproduce the east stopped tape and execute its one qualified forward arc."""
import gzip
import hashlib
import json
import os
import subprocess
import sys

import numpy as np

from dispatch import ANCHOR, CASE, EXP, HERE, OUT, QUALIFICATION, ROOT, SCREEN, load


def configure_static():
    previous = sys.modules["dispatch"]
    try:
        config = load(EXP / "v2790_static_shorter_entry_recovery/dispatch.py", "east_shorter_static_config")
        sys.modules["dispatch"] = config
        config.bind_case(CASE)
        import static_policy
        return static_policy
    finally:
        sys.modules["dispatch"] = previous


def reproduce(vehicle, runner):
    folder = ANCHOR / "vehicle"
    commands = runner.read(folder / "BODY_COMMANDS.json")
    with np.load(folder / "INITIAL_STATE.npz", allow_pickle=False) as archive:
        assert np.array_equal(vehicle.initial, archive["state"])
    assert len(commands) == 11240
    for row in commands:
        if vehicle.count % 5 == 0:
            runner.committed.reference.scan(vehicle)
        vehicle.step(row[1], row[2], row[5])
    runner.committed.reference.scan(vehicle)
    with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        for name in ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat", "time"):
            assert np.array_equal(trace[name], np.asarray([row[name] for row in vehicle.rows])), name
    for archive, values in (("SENSORS.json.gz", vehicle.sensor_rows), ("CONTACTS.json.gz", vehicle.contacts)):
        with gzip.open(folder / archive, "rt") as stream:
            assert json.load(stream) == json.loads(json.dumps(values)), archive
    assert [row[1:] for row in vehicle.commands] == [row[1:] for row in commands]


def correction(runner, vehicle, setup, environment, log, prior, authority=None):
    import policy

    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    saved = base.read(SCREEN)["entries"]["east-rp-ccr"]["screen"]
    chosen = saved["selected_forward"]
    assert log.read_bytes() == (ANCHOR / "SIGNED_BLOCKS.jsonl").read_bytes()
    assert vehicle.count == saved["root_native"] == prior["physical_steps"] == 11240
    assert np.linalg.norm(vehicle.d.qvel[:2]) <= .003 and abs(vehicle.d.qvel[5]) <= .003
    assert np.max(abs(vehicle.adapter.last[2:])) <= 1e-10
    worker = runner.worker
    fixed = environment[2]
    public = worker.public_setup(setup)
    field = policy.Gate(public).footprint
    root = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])

    def predict(requests):
        initial = fixed.rpccr_pose.initial(root)
        initial["state"][4] = root["lateral_m_s"]
        model = runner.committed.control.predictor(fixed, worker.exact, public, initial)
        return runner.certify(model, requests, 1, field, policy, public)

    assert chosen["gear"] == 1 and chosen["duration_native"] == 160 and chosen["qualified"]
    stop = np.zeros((runner.STOP, 2))
    requests = np.vstack((np.broadcast_to(chosen["command"], (160, 2)), stop))
    hold, _ = predict(stop)
    proof, poses = predict(requests)
    assert hold == saved["standalone_brake"] and proof == chosen["proof"] and hold["admitted"] and proof["admitted"]
    event = {"kind": "forward_terminal_correction", "native": vehicle.count, "motion_native": 160,
             "command": chosen["command"], "standalone_brake": hold, "proof": proof}
    if authority is not None:
        authority(vehicle.count, vehicle.count + len(requests), (vehicle.count, poses, proof))
    runner.committed.advance(vehicle, requests)
    outcome = {**prior, "classification": "other_nonarrival", "termination": "terminal_correction_complete",
               "executed_gears": [*prior["executed_gears"], {"gear": 1, "motion_native": 160, "stop_native": runner.STOP}],
               "motion_native": prior["motion_native"] + 160, "physical_steps": vehicle.count}
    with log.open("a", buffering=1) as stream:
        for row in (event, {"kind": "terminal", **outcome}):
            stream.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")
    return outcome


def capture(base, drive):
    static = configure_static()
    runner = static.frozen_reference("run.py", "east_terminal_static_predictor")
    driver, *other = runner.committed.reference.modules()
    environment = (driver, *other)
    sys.path.insert(0, str(driver.OLD))
    sys.path.insert(0, str(EXP / "v2513_heldout_map_native_admission"))
    from scene import create_vehicle
    from qualify_capability import replay_capability

    home = QUALIFICATION / CASE
    task = base.read(home / "TASK.json")
    vehicle, stats = None, None
    try:
        vehicle = create_vehicle(driver, drive, task, home / "PUBLIC_MAP.json")
        setup = base.read(vehicle.out / "SETUP.json")
        assert setup == base.read(ANCHOR / "vehicle/SETUP.json") and setup["actor"] is None
        reproduce(vehicle, runner)
        log = drive / "SIGNED_BLOCKS.jsonl"
        base.record.save(log, (ANCHOR / "SIGNED_BLOCKS.jsonl").read_bytes())
        old = json.loads((ANCHOR / "SIGNED_BLOCKS.jsonl").read_text().splitlines()[-1])
        del old["kind"]
        outcome = correction(runner, vehicle, setup, environment, log, old)
        stats = vehicle.finish()
        assert outcome["physical_steps"] == stats["fully_recorded_native"] == stats["root_guard_native_count"]
        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == vehicle.count and replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        method = "STATIC-EAST-FORWARD-TERMINAL"
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "parent_prefix_native": 11240})
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": method, "actual_native": vehicle.count, "recorded_native": vehicle.count,
            "stop_native": 2200, "normal_native": outcome["motion_native"], "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "solver_calls": 0,
            "live_sensor_packets": len(vehicle.sensor_rows),
        })
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive)], check=True)
        distance, heading = runner.pose(vehicle, task["goal_xy"], task["goal_yaw"])
        speed = stats["final_translation_speed_m_s"]
        if distance <= .45 and heading <= .15 and speed <= .03:
            outcome["classification"] = "strict_arrival"
        driver.pilot.write(drive / "RESULT.json", {**outcome, "passed": True, "matched_prefix_native": 11240,
                           "new_motion_native": 160, "new_stop_native": 2200, "new_native_queries": 0,
                           "terminal_distance_m": distance, "terminal_heading_rad": heading,
                           "terminal_speed_m_s": speed, "minimum_clearance_m": stats["minimum_actual_clearance_m"],
                           "bad_contacts": stats["bad_contacts"], "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"]})
    except Exception as error:
        if vehicle is not None and stats is None:
            vehicle.finish()
        base.record.save(drive / "FAILURE.json", base.record.transport.encoded({
            "error": f"{type(error).__name__}: {error}", "physical_steps": 0 if vehicle is None else vehicle.count,
        }))
        raise


if __name__ == "__main__":
    assert sys.argv[1:] == ["east-rp-ccr", "capture"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for key, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / key).read_bytes()).hexdigest() == sha, key
        path = OUT / "drive"
        path.mkdir()
        capture(base, path)
