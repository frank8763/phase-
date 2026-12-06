"""Reproduce the sealed east tape and execute its one qualified terminal arc."""
import hashlib
import os
import subprocess
import sys

import numpy as np

from dispatch import ANCHOR, EXP, HERE, MOTION, OUT, ROOT, SCREEN, START, STOP, load


def comparison():
    source = EXP / "v2734_east_dynamic_paired_transfer"
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", "east_correction_pair_inputs")
        return load(source / "run.py", "east_correction_pair")
    finally:
        sys.modules["dispatch"] = previous


def rebuild_saved(vehicle, commands):
    for row in commands:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(row[1], row[2], row[5])
    return vehicle.scan()


def certify(base, pair, capture, worker, environment, policy, vehicle, setup):
    assert vehicle.count == START and pair.stopped(vehicle)
    _, dense, fixed, _ = environment
    public = {name: setup[name] for name in pair.reference.PUBLIC_KEYS}
    committed = worker.committed
    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    history = []
    for row in vehicle.sensor_rows:
        actor.observe({key: row[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")})
        estimate = actor.axis_gate.estimate
        if estimate is not None and row["native_tick"] % 50 == 0:
            cells = np.asarray(estimate["outer_state_cells"])
            history.append((row["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
    packet = vehicle.sensor_rows[-1]
    assert packet["native_tick"] == START
    root = fixed.live_origin(vehicle, packet["time"])
    saved_screen = load(EXP / SCREEN.name / "dispatch.py", "east_terminal_bank_frozen_lengths")
    ages = np.arange(max(saved_screen.DURATIONS) + STOP + 1) * committed.shared.DT
    hulls = committed.shared.hull(actor, history, packet["time"], ages, worker.periodic, policy.union_belief)
    mode = next(key for key in ("periodic_history", "axis_cells", "public_strip") if hulls[key] is not None)
    lower, upper = hulls[mode]
    field = policy.Gate(public).footprint
    stop, _ = committed.zero_proof(fixed.ProductionGate(public), policy, field, root, (lower[:STOP + 1], upper[:STOP + 1]))

    screened = base.read(SCREEN / "drive/RESULT.json")["entries"]["rp-ccr"]["screen"]
    selected = screened["selected"]
    assert screened["forecast"] == mode and stop == screened["standalone_brake"] and stop["admitted"]
    assert selected["motion_native"] == MOTION and selected["qualified"]
    requests = np.vstack((np.broadcast_to(selected["command"], (MOTION, 2)), np.zeros((STOP, 2))))
    limit = len(requests) + 1
    proof, authority, states = committed.sequence_proof(fixed, worker.exact, public, policy, field, root,
                                                        (lower[:limit], upper[:limit]), requests)
    assert proof == selected["proof"] and proof["admitted"] and proof["predicted_steps"] == MOTION + STOP
    assert committed.digest(requests) == selected["requests_sha256"]
    task = pair.public_task(pair.ZERO / base.read(ANCHOR / "RESULT.json")["phase"] / "TASK.json")
    assert abs(float(np.linalg.norm(states[-1, :2] - task["goal_xy"])) - selected["terminal_distance_m"]) <= 1e-12
    event = {"native": START, "motion_native": MOTION, "stop_native": STOP, "forecast": mode,
             "observation_sha256": capture.identity(packet), "selected": selected, "standalone_brake": stop}
    return event, authority, requests


def preflight(base, pair, capture, worker, environment, policy, drive):
    setup = base.read(ANCHOR / "vehicle/SETUP.json")
    vehicle, _, _, packets, commands, _ = worker.prefix.recorded_vehicle(ANCHOR / "vehicle", setup, environment[1])
    assert rebuild_saved(vehicle, commands) == packets[-1] and vehicle.maximum_ctrl_error == 0.
    prediction, _, _ = certify(base, pair, capture, worker, environment, policy, vehicle, setup)
    base.record.save(drive / "PREFLIGHT.json", base.record.transport.encoded({"passed": True, "vehicle_steps": 0,
                                                                            "prediction": prediction}))


def capture_run(base, pair, capture, worker, environment, policy, drive, manifest):
    driver = environment[0]
    prior = base.read(ANCHOR / "RESULT.json")
    task_path = pair.ZERO / prior["phase"] / "TASK.json"
    task, known = base.read(task_path), base.read(task_path.with_name("PUBLIC_MAP.json"))
    scene = load(EXP / "v2706_north_dynamic_native_zero/scene.py", "east_terminal_measured_scene")
    vehicle, stats = None, None
    try:
        vehicle, _ = scene.make_vehicle(driver, drive, task, known)
        setup = base.read(vehicle.out / "SETUP.json")
        assert setup == base.read(ANCHOR / "vehicle/SETUP.json")
        pair.reference.reproduce(vehicle, ANCHOR, START, worker.committed.reference)
        event, _, commands = certify(base, pair, capture, worker, environment, policy, vehicle, setup)
        assert event == base.read(drive / "PREFLIGHT.json")["prediction"]
        driver.pilot.write(drive / "CORRECTION_AUTHORITY.json", event)
        worker.committed.advance(vehicle, commands)
        assert vehicle.count == START + MOTION + STOP and pair.stopped(vehicle)
        stats = vehicle.finish()
        assert vehicle.count == stats["fully_recorded_native"] == stats["root_guard_native_count"]
        assert stats["bad_contacts"] == 0 and stats["minimum_actual_clearance_m"] >= .15
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == vehicle.count
        assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        method = "EAST-DYNAMIC-FORWARD-TERMINAL"
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "commit": manifest["commit"]})
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": method, "normal_native": START + MOTION, "stop_native": STOP, "solver_calls": 0,
            "actual_native": vehicle.count, "recorded_native": vehicle.count, "bad_contacts": 0,
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "live_sensor_packets": len(vehicle.sensor_rows),
        })
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive)], check=True)
        distance, heading = worker.committed.reference.distance(vehicle, task)
        speed = stats["final_translation_speed_m_s"]
        arrived = distance <= .45 and heading <= .15 and speed <= .03
        driver.pilot.write(drive / "RESULT.json", {"passed": True, "phase": prior["phase"],
            "original_classification": prior["classification"], "classification": "strict_arrival" if arrived else "other_nonarrival",
            "physical_steps": vehicle.count, "matched_prefix_native": START, "new_motion_native": MOTION, "stop_native": STOP,
            "terminal_distance_m": distance, "terminal_heading_error_rad": heading, "terminal_speed_m_s": speed,
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "bad_contacts": 0, "replay_error": 0.,
            "new_native_queries": 0, "new_formal_assignments": 0})
    except Exception as error:
        if vehicle is not None and stats is None:
            vehicle.finish()
        base.record.save(drive / "FAILURE.json", base.record.transport.encoded(
            {"error": f"{type(error).__name__}: {error}", "physical_steps": 0 if vehicle is None else vehicle.count}))
        raise


def main():
    args = sys.argv[1:]
    assert args in (["saved", "preflight"], ["east", "capture"]) and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")
        for name, digest in manifest["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        sys.path.insert(1, str(EXP / "v2281_strong_common_comparison"))
        drive = OUT / "drive"
        drive.mkdir(exist_ok=True)
        try:
            pair = comparison()
            _, capture, worker, environment = pair.modules()
            import policy

            if args[1] == "preflight":
                preflight(base, pair, capture, worker, environment, policy, drive)
            else:
                capture_run(base, pair, capture, worker, environment, policy, drive, manifest)
        except Exception as error:
            if not (drive / "FAILURE.json").is_file():
                base.record.save(drive / "FAILURE.json", base.record.transport.encoded(
                    {"error": f"{type(error).__name__}: {error}", "physical_steps": 0}))
            raise


if __name__ == "__main__":
    main()
