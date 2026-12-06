"""Replay the measured stop, certify one reverse arc and record the full brake."""
import hashlib
import math
import os
import subprocess
import sys

import numpy as np

from dispatch import COMMAND, EXP, HERE, METHOD, MOTION, OUT, PRIOR_END, ROOT, ROOT_DRIVE, SCREEN, STOP, load


common = load(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py")
worker = common.bind_worker()
scoped = common.physical
read, committed = worker.read, worker.committed
SCAN_STRIDE = 5


def reproduce(vehicle, commands):
    scan = committed.reference.scan
    for command in commands:
        if vehicle.count % SCAN_STRIDE == 0:
            scan(vehicle)
        vehicle.step(command[1], command[2], command[5])
    scan(vehicle)


def rear_pose(body):
    x, y, yaw = body[:3]
    return [x - .30 * math.cos(yaw), y - .30 * math.sin(yaw), yaw]


def decision(vehicle, setup, modules):
    _, dense, fixed, _ = modules
    assert vehicle.count == PRIOR_END
    result = read(SCREEN / "drive/RESULT.json")
    selected = result["selected"]
    public = worker.public_setup(setup)
    import policy

    tracker = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    _, history, fault = committed.control.geometry_screen.phase_history(tracker, vehicle.sensor_rows)
    assert fault is None
    epoch = vehicle.sensor_rows[-1]["time"]
    shared = committed.shared
    ages = np.arange(1600 + STOP + 1) * shared.DT
    envelopes = shared.hull(tracker, history, epoch, ages, worker.periodic, policy.union_belief)
    lower, upper = envelopes["periodic_history"]
    field = policy.Gate(public).footprint
    origin = fixed.live_origin(vehicle, epoch)
    stop_proof, fallback = committed.zero_proof(fixed.ProductionGate(public), policy, field, origin,
                                               (lower[:STOP + 1], upper[:STOP + 1]))
    assert stop_proof == result["standalone_brake"] and stop_proof["admitted"]
    initial = fixed.rpccr_pose.initial(origin)
    initial["state"][4] = origin["lateral_m_s"]
    assert np.linalg.norm(initial["state"][3:5]) <= .003 and abs(initial["state"][5]) <= .003
    assert np.max(abs(np.asarray(initial["last_ctrl"])[2:])) <= 1e-10

    predictor = committed.control.predictor(fixed, worker.exact, public, initial)
    states = [predictor.state.copy()]
    controls = []
    for tick in range(MOTION + STOP):
        state, target = predictor.step(*(COMMAND if tick < MOTION else (0., 0.)))
        states.append(state)
        controls.append(target)
    states, controls = np.asarray(states), np.asarray(controls)
    poses = states[:, :3]
    reverse_only = bool(controls[:, 2:].max() <= 1e-10)
    gear_rest = bool(np.max(abs(controls[-1, 2:])) <= 1e-10 and
                     np.linalg.norm(states[-1, 3:5]) <= .003 and abs(states[-1, 5]) <= .003)
    legal = (reverse_only and gear_rest and
             committed.control.legal_state(states, controls, initial["last_ctrl"], public))
    static = float(policy.pose_values(field, poses).min() - shared.GEOMETRY_PADDING)
    proof, authority = committed.certificate(policy, field, poses, (lower[:len(poses)], upper[:len(poses)]),
                                             vehicle.count, legal, static)
    control_hash = committed.digest(controls)
    matching = proof == selected["proof"] and control_hash == selected["controls_sha256"]
    move = MOTION if proof["admitted"] and matching else 0
    return {"command": list(COMMAND), "motion_native": move, "stop_native": STOP,
            "matched_screen": matching, "standalone_brake": stop_proof, "reverse_and_brake": proof,
            "predicted_controls_sha256": control_hash}, authority if move else fallback


def capture(drive, modules):
    driver = modules[0]
    refuge = worker.prefix.refuge_for("west")
    folder = ROOT_DRIVE / "vehicle"
    setup = read(folder / "SETUP.json")
    entry = scoped.PRIOR / scoped.scope_for("west")
    task, known = (read(entry / name) for name in ("TASK.json", "PUBLIC_MAP.json"))
    scene = load(EXP / "v2522_heldout_dynamic_zero_admission/run.py")
    commands = read(folder / "BODY_COMMANDS.json")
    assert len(commands) == PRIOR_END
    vehicle = None
    stats = None
    try:
        vehicle, _ = scene.make_vehicle(driver, drive, task, known)
        assert read(vehicle.out / "SETUP.json") == setup
        with np.load(folder / "INITIAL_STATE.npz", allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial, initial["state"])
        reproduce(vehicle, commands)
        refuge.match_prefix(vehicle, folder, PRIOR_END)
        assert [row[1:] for row in vehicle.commands] == [row[1:] for row in commands]
        before = rear_pose(vehicle.body())
        value, _ = decision(vehicle, setup, modules)
        driver.pilot.write(drive / "REVERSE_DECISION.json", value)
        move = value["motion_native"]
        committed.advance(vehicle, np.broadcast_to(COMMAND, (move, 2)))
        committed.advance(vehicle, np.zeros((STOP, 2)))
        stats = vehicle.finish()
        steps = PRIOR_END + move + STOP
        assert steps == stats["fully_recorded_native"] == stats["root_guard_native_count"]

        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == steps
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True})
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": METHOD, "actual_native": steps, "recorded_native": steps, "stop_native": STOP,
            "normal_native": PRIOR_END + move, "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "solver_calls": 0,
            "live_sensor_packets": len(vehicle.sensor_rows)})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), METHOD], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive)], check=True)

        terminal = rear_pose(vehicle.body())
        target = read(SCREEN / "drive/RESULT.json")["target_forward_join_rear_pose"]
        position_error = math.dist(terminal[:2], target[:2])
        yaw_error = abs(math.remainder(terminal[2] - target[2], math.tau))
        distance, heading = refuge.reference.distance(vehicle, task)
        if move:
            classification = "other_nonarrival"
        elif value["matched_screen"] or not value["reverse_and_brake"]["admitted"]:
            classification = "safety_refusal"
        else:
            classification = "technical_censor"
        driver.pilot.write(drive / "RESULT.json", {
            "passed": True, "classification": classification,
            "physical_steps": steps, "matched_prefix_native": PRIOR_END, "reverse_native": move, "stop_native": STOP,
            "rear_axle_displacement_m": math.dist(before[:2], terminal[:2]), "actual_terminal_rear_pose": terminal,
            "actual_join_position_error_m": position_error, "actual_join_yaw_error_rad": yaw_error,
            "in_planned_join_window": bool(move and position_error <= .04 and yaw_error <= .04),
            "terminal_distance_m": distance, "heading_error_rad": heading, "forward_authority": False,
            "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"], "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "new_formal_assignments": 0})
    except Exception as error:
        if vehicle is not None and stats is None:
            vehicle.finish()
        driver.pilot.write(drive / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                           "physical_steps": None if vehicle is None else vehicle.count})
        raise


def main():
    assert sys.argv[1:] == ["west-rpp", "capture"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for path, sha in read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        modules = committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        drive = OUT / "drive"
        drive.mkdir()
        capture(drive, modules)


if __name__ == "__main__":
    main()
