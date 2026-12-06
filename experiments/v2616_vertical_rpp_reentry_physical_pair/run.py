"""Execute one native RPP route arm at the audited post-retreat stop."""
import hashlib
import json
import math
import os
import subprocess
import sys

import numpy as np

from dispatch import COMMON, EXP, FORECAST, GEOMETRY, HERE, LABELS, METHOD, MOTION, OUT, PRIOR_END, ROOT, ROOT_DRIVE, SCREEN, STOP, load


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


def decision(vehicle, setup, modules, proof):
    _, dense, fixed, _ = modules
    assert vehicle.count == PRIOR_END
    public = worker.public_setup(setup)
    import policy

    tracker = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    _, history, fault = committed.control.geometry_screen.phase_history(tracker, vehicle.sensor_rows)
    assert fault is None
    epoch = vehicle.sensor_rows[-1]["time"]
    shared = committed.shared
    ages = np.arange(FORECAST + STOP + 1) * shared.DT
    envelopes = shared.hull(tracker, history, epoch, ages, worker.periodic, policy.union_belief)
    expected = read(SCREEN / "drive/RESULT.json")
    lower, upper = envelopes[expected["envelope"]]
    field = policy.Gate(public).footprint
    origin = fixed.live_origin(vehicle, epoch)
    stop_proof, fallback = committed.zero_proof(fixed.ProductionGate(public), policy, field, origin,
                                               (lower[:STOP + 1], upper[:STOP + 1]))
    assert stop_proof == expected["standalone_brake"] and stop_proof["admitted"]
    initial = fixed.rpccr_pose.initial(origin)
    assert np.linalg.norm(vehicle.d.qvel[:2]) <= .003 and abs(initial["state"][5]) <= .003
    assert np.max(abs(np.asarray(initial["last_ctrl"])[2:])) <= 1e-10
    command = proof["query"]["command"]
    requests = np.vstack((np.broadcast_to(command, (MOTION, 2)), np.zeros((STOP, 2))))
    end = len(requests) + 1
    certificate, authority, _ = committed.sequence_proof(
        fixed, worker.exact, public, policy, field, origin, (lower[:end], upper[:end]), requests)
    return stop_proof, certificate, fallback, authority


def native_input(vehicle, setup, modules, manifest, label, drive):
    driver = modules[0]
    original = read(COMMON / "TASK.json")
    rebuilt = read(GEOMETRY / "drive/RESULT.json")["forward_search"]["task"]
    expected = read(SCREEN / "drive/RESULT.json")
    path = original["path"][expected["original_route_suffix_index"]:] if label == "original" else rebuilt["path"]
    public = worker.public_setup(setup)
    folder = drive / "SOLVER"
    inputs = folder / "inputs"
    inputs.mkdir(parents=True)
    (inputs / "SETUP.json").write_text(json.dumps(public, sort_keys=True) + "\n")
    view = worker.native.ControllerView(vehicle, vehicle.sensor_rows[-1], inputs)
    query = worker.native.native_query(driver, manifest, "RPP", {"path": path, "goal_xy": original["goal_xy"]}, view, folder)
    if "command" in query:
        query["command"] = [value if math.isfinite(value) else str(value) for value in query["command"]]
    return query


def command_identity(query):
    return (query.get("status"), query.get("command"), query.get("native_receipt", {}).get("costmap_sha256"))

def capture(drive, modules, label, manifest):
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
        before, _ = refuge.reference.distance(vehicle, task)
        expected = read(SCREEN / "drive/RESULT.json")["routes"][label]
        hold, certificate, _, _ = decision(vehicle, setup, modules, expected)
        query = native_input(vehicle, setup, modules, manifest, label, drive)
        matching = command_identity(query) == command_identity(expected["query"])
        certificate_match = certificate == expected["horizons"][str(MOTION)]["proof"]
        move = MOTION if matching and certificate_match and certificate["admitted"] else 0
        value = {"query": query, "matching_query": matching, "matching_certificate": certificate_match,
                 "motion_native": move, "stop_native": STOP, "standalone_brake": hold, "motion_and_brake": certificate}
        driver.pilot.write(drive / "DEPARTURE_DECISION.json", value)
        if move:
            committed.advance(vehicle, np.broadcast_to(query["command"], (move, 2)))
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
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "solver_calls": 1,
            "live_sensor_packets": len(vehicle.sensor_rows)})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), METHOD], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), label], check=True)

        distance, heading = refuge.reference.distance(vehicle, task)
        if move:
            classification = "other_nonarrival"
        elif not matching or (certificate["admitted"] and not certificate_match):
            classification = "technical_censor"
        else:
            classification = "safety_refusal"
        driver.pilot.write(drive / "RESULT.json", {
            "passed": True, "classification": classification, "route": label,
            "physical_steps": steps, "matched_prefix_native": PRIOR_END, "motion_native": move, "stop_native": STOP,
            "measured_progress_m": before - distance, "terminal_distance_m": distance, "heading_error_rad": heading,
            "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"], "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "new_formal_assignments": 0})
    except Exception as error:
        if vehicle is not None and stats is None:
            vehicle.finish()
        driver.pilot.write(drive / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                           "physical_steps": None if vehicle is None else vehicle.count})
        raise


def main():
    label, stage = sys.argv[1:]
    assert label in LABELS and stage == "capture"
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = read(OUT / "SOURCE_READBACK.json")["files"]
        for path, sha in manifest.items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        modules = committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        drive = OUT / label / "drive"
        drive.mkdir(parents=True)
        capture(drive, modules, label, manifest)


if __name__ == "__main__":
    main()
