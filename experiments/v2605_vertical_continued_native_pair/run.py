"""Reproduce an audited full stop, then execute a fresh certified commitment."""
import hashlib
import json
import math
import os
import subprocess
import sys

import numpy as np

from dispatch import ARMS, BLOCK, EXP, HERE, OUT, PARENT, PRIOR_END, ROOT, SOURCE, STOP, load


short = load(EXP / "v2602_vertical_native_2600_pair/dispatch.py")
scoped = short.bind_worker(short.physical.HERE)
frozen = load(short.physical.HERE / "run.py", "continued_native_frozen_driver")
read, prefix, committed = frozen.read, frozen.prefix, frozen.committed


def reproduce(vehicle, setup, task, modules, refuge, base, directory, label, match):
    source = PARENT / label / "drive"
    observation = prefix.approach(vehicle, setup, task, modules, refuge, base, "west", directory, match)
    previous = read(source / "DECISION.json")
    query = previous["query"]
    decision, _ = frozen.decision(vehicle, setup, modules, refuge, "west", ARMS[label], query)
    assert {"observation": observation, "query": query, **decision} == previous
    assert decision["advance_native"] == scoped.BLOCK
    committed.advance(vehicle, np.broadcast_to(query["command"], (scoped.BLOCK, 2)))
    committed.advance(vehicle, np.zeros((STOP, 2)))
    assert vehicle.count == PRIOR_END
    match(vehicle, source / "vehicle", PRIOR_END, True)


def next_authority(vehicle, setup, task, modules, method, query):
    _, dense, fixed, _ = modules
    import policy

    expected = read(SOURCE / "drive/RESULT.json")["roots"][method]
    public = frozen.public_setup(setup)
    assert vehicle.count == expected["root_native"] == PRIOR_END
    instant = vehicle.sensor_rows[-1]["time"]
    field, gate = policy.Gate(public).footprint, fixed.ProductionGate(public)
    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    first, history, fault = committed.control.geometry_screen.phase_history(actor, vehicle.sensor_rows)
    assert first == expected["first_track_native"] and fault is None
    ages = np.arange(3400 + STOP + 1) * committed.shared.DT
    envelopes = committed.shared.hull(actor, history, instant, ages, frozen.periodic, policy.union_belief)
    assert expected["envelope"] == "periodic_history" and envelopes["periodic_history"] is not None
    lower, upper = envelopes["periodic_history"]
    root = fixed.live_origin(vehicle, instant)
    stop, standstill = committed.zero_proof(gate, policy, field, root, (lower[:STOP + 1], upper[:STOP + 1]))
    assert stop == expected["standalone_brake"] and stop["admitted"]
    verdict = {"root_native": PRIOR_END, "standalone_brake": stop, "motion_and_brake": None,
               "advance_native": 0, "classification": "technical_censor"}
    if query["status"] != "in_domain" or query["command"] != expected["native_query"]["command"]:
        return verdict, standstill
    assert abs(math.dist(vehicle.body()[:2], task["goal_xy"]) - expected["goal_distance_before_m"]) <= 1e-10
    commands = np.vstack((np.broadcast_to(query["command"], (BLOCK, 2)), np.zeros((STOP, 2))))
    count = len(commands) + 1
    certificate, authority, _ = committed.sequence_proof(
        fixed, frozen.exact, public, policy, field, root, (lower[:count], upper[:count]), commands)
    verdict["motion_and_brake"] = certificate
    if not certificate["admitted"]:
        verdict["classification"] = "safety_refusal"
        return verdict, standstill
    if certificate != expected["horizons"][str(BLOCK)]["proof"]:
        return verdict, standstill
    verdict.update(advance_native=BLOCK, classification="committed_block")
    return verdict, authority


def capture(base, label, drive, manifest):
    method = ARMS[label]
    refuge = prefix.refuge_for("west")
    modules = refuge.reference.modules()
    driver = modules[0]
    source = PARENT / label / "drive"
    setup = read(source / "vehicle/SETUP.json")
    entry = scoped.PRIOR / scoped.scope_for("west")
    task, known = (read(entry / name) for name in ("TASK.json", "PUBLIC_MAP.json"))
    scene = load(EXP / "v2522_heldout_dynamic_zero_admission/run.py")
    vehicle = None
    try:
        vehicle, _ = scene.make_vehicle(driver, drive, task, known)
        assert read(vehicle.out / "SETUP.json") == setup
        with np.load(source / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial, initial["state"])

        def match(actual, anchor, native, check_contacts):
            if check_contacts:
                refuge.match_prefix(actual, anchor, native)
            else:
                refuge.reference.verify_prefix(actual, anchor)

        reproduce(vehicle, setup, task, modules, refuge, base, drive, label, match)
        task = read(scoped.ROUTE / scoped.scope_for("west") / "TASK.json")
        expected = read(SOURCE / "drive/RESULT.json")["roots"][method]
        pos = vehicle.body()
        rear = np.asarray(pos[:2]) - .3 * np.array([math.cos(pos[2]), math.sin(pos[2])])
        route = np.asarray(task["path"])
        route_begin = min(int(np.argmin(np.linalg.norm(route[:, :2] - rear, axis=1))), len(route) - 2)
        assert route_begin == expected["route_suffix_index"]
        solver_task = {"path": route[route_begin:].tolist(), "goal_xy": task["goal_xy"]}
        inputs = drive / "SOLVER/inputs"
        inputs.mkdir(parents=True)
        (inputs / "SETUP.json").write_text(json.dumps(frozen.public_setup(setup), sort_keys=True) + "\n")
        view = frozen.native.ControllerView(vehicle, vehicle.sensor_rows[-1], inputs)
        sys.path.insert(0, str(driver.OLD))
        query = frozen.native.native_query(driver, manifest, method, solver_task, view, inputs.parent)
        if "command" in query:
            query["command"] = [value if math.isfinite(value) else str(value) for value in query["command"]]
        verdict, _ = next_authority(vehicle, setup, task, modules, method, query)
        driver.pilot.write(drive / "NEXT_DECISION.json", {"query": query, **verdict})
        before, _ = refuge.reference.distance(vehicle, task)
        move = verdict["advance_native"]
        if move:
            committed.advance(vehicle, np.broadcast_to(query["command"], (move, 2)))
        committed.advance(vehicle, np.zeros((STOP, 2)))
        stats = vehicle.finish()
        native = PRIOR_END + move + STOP
        assert native == stats["fully_recorded_native"] == stats["root_guard_native_count"]
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == native
        name = "CONTINUED-COMMITMENT-" + label.upper()
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True})
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": name, "actual_native": native, "recorded_native": native, "stop_native": STOP,
            "normal_native": PRIOR_END + move, "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "solver_calls": 1,
            "live_sensor_packets": len(vehicle.sensor_rows)})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), name], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), label], check=True)
        distance, heading = refuge.reference.distance(vehicle, task)
        status = verdict["classification"]
        if status == "committed_block":
            arrived = distance <= .45 and heading <= .15 and stats["final_translation_speed_m_s"] <= .03
            status = "strict_arrival" if arrived else "other_nonarrival"
        driver.pilot.write(drive / "RESULT.json", {
            "passed": True, "classification": status, "physical_steps": native, "matched_late_prefix_native": PRIOR_END,
            "advance_native": move, "stop_native": STOP, "terminal_distance_m": distance,
            "measured_distance_reduction_m": before - distance, "heading_error_rad": heading,
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "bad_contacts": stats["bad_contacts"],
            "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"]})
    except Exception as error:
        if vehicle is not None:
            vehicle.finish()
        driver.pilot.write(drive / "FAILURE.json", {
            "error": f"{type(error).__name__}: {error}", "physical_steps": None if vehicle is None else vehicle.count})
        raise


def main():
    label, stage = sys.argv[1:]
    assert label in ARMS and stage == "capture"
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    drive = OUT / label / "drive"
    with base.locks():
        manifest = read(OUT / "SOURCE_READBACK.json")["files"]
        for name, sha in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        drive.mkdir(parents=True)
        capture(base, label, drive, manifest)


if __name__ == "__main__":
    main()
