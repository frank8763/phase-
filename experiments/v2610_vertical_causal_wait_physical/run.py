"""Reproduce the measured stop, wait under a certificate, and recheck the motion."""
import hashlib
import os
import subprocess
import sys

import numpy as np

from dispatch import EXP, HERE, MOVE, OUT, PARENT_DRIVE, PRIOR_END, ROOT, SCREEN, STOP, WAIT, load


common = load(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py")
worker = common.bind_worker()
scoped = common.physical
read, committed = worker.read, worker.committed


def reproduce(vehicle, original):
    scan = committed.reference.scan
    for command in original:
        if vehicle.count % 5 == 0:
            scan(vehicle)
        vehicle.step(command[1], command[2], command[5])
    scan(vehicle)


def forecast(vehicle, public, modules, length):
    _, dense, _, _ = modules
    import policy

    tracker = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    _, history, fault = committed.control.geometry_screen.phase_history(tracker, vehicle.sensor_rows)
    if fault is not None:
        return None, fault
    epoch = vehicle.sensor_rows[-1]["time"]
    ages = np.arange(length + 1) * committed.shared.DT
    envelopes = committed.shared.hull(tracker, history, epoch, ages, worker.periodic, policy.union_belief)
    return envelopes["periodic_history"], None


def initial_certificate(vehicle, setup, modules):
    assert vehicle.count == PRIOR_END
    result = read(SCREEN / "drive/RESULT.json")["roots"]["DWA"]
    selected = result["selected"]
    assert (selected["wait_native"], selected["motion_native"]) == (WAIT, MOVE)
    wait_expected, = [row for row in result["waits"] if row["wait_native"] == WAIT]
    parameters = load(EXP / "v2609_vertical_geometry_timing_salvage/dispatch.py")
    public = worker.public_setup(setup)
    longest = parameters.WAITS[-1] + parameters.DWA_LENGTHS[-1] + STOP
    bounds, fault = forecast(vehicle, public, modules, longest)
    assert fault is None and bounds is not None
    import policy

    _, _, fixed, _ = modules
    root = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
    field = policy.Gate(public).footprint
    lower, upper = bounds
    hold, fallback, _ = committed.sequence_proof(
        fixed, worker.exact, public, policy, field, root, (lower[:WAIT + STOP + 1], upper[:WAIT + STOP + 1]),
        np.zeros((WAIT + STOP, 2)))
    path = np.vstack((np.zeros((WAIT, 2)), np.broadcast_to(selected["command"], (MOVE, 2)), np.zeros((STOP, 2))))
    combined, _, _ = committed.sequence_proof(
        fixed, worker.exact, public, policy, field, root, (lower[:len(path) + 1], upper[:len(path) + 1]), path)
    assert hold == wait_expected["wait_and_stop"] and combined == selected["proof"]
    assert hold["admitted"] and combined["admitted"]
    decision = {"wait_native": WAIT, "motion_native": MOVE, "command": selected["command"],
                "wait_and_stop": hold, "wait_motion_and_stop": combined}
    return decision, fallback


def switch_certificate(vehicle, setup, modules, command):
    assert vehicle.count == PRIOR_END + WAIT
    public = worker.public_setup(setup)
    bounds, fault = forecast(vehicle, public, modules, MOVE + STOP)
    decision = {"switch_native": vehicle.count, "command": command, "advance_native": 0,
                "tracking_fault": fault, "standalone_brake": None, "motion_and_brake": None}
    if bounds is None:
        decision["classification"] = "technical_censor" if fault is not None else "safety_refusal"
        return decision, None
    import policy

    _, _, fixed, _ = modules
    origin = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
    field = policy.Gate(public).footprint
    gate = fixed.ProductionGate(public)
    lower, upper = bounds
    stop, _ = committed.zero_proof(gate, policy, field, origin, (lower[:STOP + 1], upper[:STOP + 1]))
    requests = np.vstack((np.broadcast_to(command, (MOVE, 2)), np.zeros((STOP, 2))))
    proof, authority, _ = committed.sequence_proof(fixed, worker.exact, public, policy, field, origin, bounds, requests)
    decision.update(standalone_brake=stop, motion_and_brake=proof, classification="safety_refusal")
    if stop["admitted"] and proof["admitted"]:
        decision.update(advance_native=MOVE, classification="committed_block")
        return decision, authority
    return decision, None


def capture(drive, modules):
    driver = modules[0]
    prefix = worker.prefix
    refuge = prefix.refuge_for("west")
    folder = PARENT_DRIVE / "vehicle"
    setup = read(folder / "SETUP.json")
    entry = scoped.PRIOR / scoped.scope_for("west")
    task, known = (read(entry / name) for name in ("TASK.json", "PUBLIC_MAP.json"))
    scene = load(EXP / "v2522_heldout_dynamic_zero_admission/run.py")
    commands = read(folder / "BODY_COMMANDS.json")
    assert len(commands) == PRIOR_END
    vehicle = None
    try:
        vehicle, _ = scene.make_vehicle(driver, drive, task, known)
        assert read(vehicle.out / "SETUP.json") == setup
        with np.load(folder / "INITIAL_STATE.npz", allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial, initial["state"])
        reproduce(vehicle, commands)
        refuge.match_prefix(vehicle, folder, PRIOR_END)
        assert [row[1:] for row in vehicle.commands] == [row[1:] for row in commands]
        entry_decision, _ = initial_certificate(vehicle, setup, modules)
        driver.pilot.write(drive / "WAIT_DECISION.json", entry_decision)
        before, _ = refuge.reference.distance(vehicle, task)
        committed.advance(vehicle, np.zeros((WAIT, 2)))
        decision, _ = switch_certificate(vehicle, setup, modules, entry_decision["command"])
        driver.pilot.write(drive / "SWITCH_DECISION.json", decision)
        move = decision["advance_native"]
        if move:
            committed.advance(vehicle, np.broadcast_to(decision["command"], (move, 2)))
        committed.advance(vehicle, np.zeros((STOP, 2)))
        stats = vehicle.finish()
        steps = PRIOR_END + WAIT + move + STOP
        assert steps == stats["fully_recorded_native"] == stats["root_guard_native_count"]
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == steps
        name = "WEST-DWA-CAUSAL-WAIT"
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True})
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": name, "actual_native": steps, "recorded_native": steps, "stop_native": STOP,
            "normal_native": PRIOR_END + WAIT + move, "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "solver_calls": 0,
            "live_sensor_packets": len(vehicle.sensor_rows)})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), name], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive)], check=True)
        distance, heading = refuge.reference.distance(vehicle, task)
        status = decision["classification"]
        if status == "committed_block":
            arrived = distance <= .45 and heading <= .15 and stats["final_translation_speed_m_s"] <= .03
            status = "strict_arrival" if arrived else "other_nonarrival"
        driver.pilot.write(drive / "RESULT.json", {"passed": True, "classification": status,
            "physical_steps": steps, "matched_late_prefix_native": PRIOR_END, "wait_native": WAIT,
            "advance_native": move, "stop_native": STOP, "measured_distance_reduction_m": before - distance,
            "terminal_distance_m": distance, "heading_error_rad": heading, "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"],
            "bad_contacts": stats["bad_contacts"], "minimum_clearance_m": stats["minimum_actual_clearance_m"]})
    except Exception as error:
        if vehicle is not None:
            vehicle.finish()
        driver.pilot.write(drive / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                           "physical_steps": None if vehicle is None else vehicle.count})
        raise


def main():
    assert sys.argv[1:] == ["west-dwa", "capture"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    modules = committed.reference.modules()
    sys.path.insert(0, str(modules[0].OLD))
    with base.locks():
        for path, sha in read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        drive = OUT / "drive"
        drive.mkdir()
        capture(drive, modules)


if __name__ == "__main__":
    main()
