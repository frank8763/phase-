"""Make one certified stationary observation refresh and query at its endpoint."""
import hashlib
import importlib.util
import os
import subprocess
import sys

import numpy as np

from dispatch import ANCHOR, COMPARISON, EXP, HERE, OUT, PILOT, PRIOR_SCREEN, ROOT, load


START, STOP = 6100, 2200


def comparison():
    source = EXP / COMPARISON.name
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", "phase_v2761_north_inputs")
        return load(source / "run.py", "phase_v2761_north_comparison")
    finally:
        sys.modules["dispatch"] = previous


def authority(vehicle, setup, capture, worker, environment, policy):
    _, dense, fixed, _ = environment
    public = {key: setup[key] for key in ("known", "actuator_ids", "limits", "slew_per_second", "dt")}
    committed = worker.committed
    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    history = []
    for row in vehicle.sensor_rows:
        packet = {key: row[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")}
        actor.observe(packet)
        estimate = actor.axis_gate.estimate
        if estimate is not None and packet["native_tick"] % 50 == 0:
            cells = np.asarray(estimate["outer_state_cells"])
            history.append((packet["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
    packet = vehicle.sensor_rows[-1]
    assert packet["native_tick"] == vehicle.count
    stamp = packet["time"]
    root = fixed.live_origin(vehicle, stamp)
    ages = np.arange(capture.DURATIONS[0] + STOP + 1) * committed.shared.DT
    hulls = committed.shared.hull(actor, history, stamp, ages, worker.periodic, policy.union_belief)
    mode = next(key for key in ("periodic_history", "axis_cells", "public_strip") if hulls[key] is not None)
    bounds = tuple(item[:STOP + 1] for item in hulls[mode])
    gate = fixed.ProductionGate(public)
    field = policy.Gate(public).footprint
    proof, certificate = committed.zero_proof(gate, policy, field, root, bounds)
    return packet, mode, proof, certificate


def refresh(base, manifest):
    pair = comparison()
    static, capture, worker, environment = pair.modules()
    import policy

    driver = environment[0]
    old_result = base.read(ANCHOR / "RESULT.json")
    task_path = pair.ZERO / old_result["phase"] / "TASK.json"
    task, known = base.read(task_path), base.read(task_path.with_name("PUBLIC_MAP.json"))
    scene = load(EXP / "v2706_north_dynamic_native_zero/scene.py", "phase_v2761_bound_scene")
    drive = OUT / "drive"
    drive.mkdir()
    vehicle, finished = None, False
    try:
        vehicle, _ = scene.make_vehicle(driver, drive, task, known)
        setup = base.read(vehicle.out / "SETUP.json")
        assert setup == base.read(ANCHOR / "vehicle/SETUP.json")
        pair.reference.reproduce(vehicle, ANCHOR, START, worker.committed.reference)
        assert pair.stopped(vehicle)
        packet, mode, proof, _ = authority(vehicle, setup, capture, worker, environment, policy)
        old_screen = base.read(PRIOR_SCREEN / "drive/RESULT.json")["roots"]["positive-rp-ccr"]
        assert mode == "periodic_history" and proof["admitted"] and proof["predicted_steps"] == STOP
        assert proof == old_screen["standalone_brakes"][mode] and capture.identity(packet) == old_screen["observation_sha256"]
        driver.pilot.write(drive / "REFRESH_AUTHORITY.json", {"proof": proof, "forecast_mode": mode,
                          "observation_sha256": capture.identity(packet), "start_native": START, "end_native": START + STOP})
        worker.committed.advance(vehicle, np.zeros((STOP, 2)))
        assert vehicle.count == START + STOP and pair.stopped(vehicle)
        stats = vehicle.finish()
        finished = True
        assert stats["fully_recorded_native"] == stats["root_guard_native_count"] == START + STOP
        assert stats["bad_contacts"] == 0 and stats["minimum_actual_clearance_m"] >= .15
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == START + STOP and replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        method = "NORTH-OFFSET-STATIONARY-REFRESH"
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
        driver.pilot.write(drive / "RESULT.json", {"passed": True, "phase": old_result["phase"], "stop_native": STOP,
                           "physical_steps": START + STOP, "new_stationary_steps": STOP, "new_forward_steps": 0,
                           "terminal_distance_m": distance, "heading_error_rad": heading,
                           "terminal_speed_m_s": stats["final_translation_speed_m_s"], "bad_contacts": 0,
                           "minimum_clearance_m": stats["minimum_actual_clearance_m"], "replay_error": 0.})
        planner = driver.OLD / "rpccr_planner.py"
        assert hashlib.sha256(planner.read_bytes()).hexdigest() == manifest[str(planner.relative_to(ROOT))]
        assert importlib.util.find_spec("rpccr_planner").origin == str(planner)
        screen = load(EXP / PRIOR_SCREEN.name / "run.py", "phase_v2761_refreshed_proposal_screen")
        screen.PILOT, screen.OUT = OUT, OUT
        options = screen.screen(base, pair, static, capture, worker, environment, policy, manifest, "")
        driver.pilot.write(drive / "METHOD_SCREEN.json", {"root": options, "new_proposal_calls": options["new_proposal_calls"],
                           "new_vehicle_steps_after_refresh": 0})
    except Exception as error:
        base.record.save(drive / "FAILURE.json", base.record.transport.encoded({
            "error": f"{type(error).__name__}: {error}", "physical_steps": 0 if vehicle is None else vehicle.count,
        }))
        if vehicle is not None and not finished:
            vehicle.finish()
        raise


def main():
    assert sys.argv[1:] == ["stationary", "capture"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, digest in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        refresh(base, manifest)


if __name__ == "__main__":
    main()
