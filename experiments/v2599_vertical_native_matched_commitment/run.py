"""Re-query one native method at a measured root and execute its certified block."""
import hashlib
import json
import os
import subprocess
import sys

import numpy as np

from dispatch import ARMS, BLOCK, EPISODES, EXP, HERE, OUT, PRIOR, READY, ROOT, ROUTE, STOP, load, qualified, scope_for


prefix = load(EXP / "v2596_vertical_axis_envelope_physical/run.py", "physical_native_approach")
native = load(EXP / "v2469_dynamic_native_proposal_binding/run.py", "physical_native_query")
periodic = load(EXP / "v2361_crossing_periodic_constraint_tube/tube.py")
committed, exact, read = prefix.committed, prefix.exact, prefix.read


def public_setup(setup):
    return {key: setup[key] for key in ("known", "actuator_ids", "limits", "slew_per_second", "dt")}


def expected_proposal(phase, method):
    return read(qualified.OUT / "drive/RESULT.json")["phases"][phase]["proposals"][method]


def decision(vehicle, setup, modules, refuge, phase, method, query):
    _, dense, fixed, _ = modules
    import policy

    _, departure, controls = EPISODES[phase]
    assert vehicle.count == departure
    public = public_setup(setup)
    prod, field = fixed.ProductionGate(public), policy.Gate(public).footprint
    fallback_proof, fallback = refuge.stop_certificate(fixed, prod, policy, field, vehicle)
    assert fallback_proof["admitted"]
    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    _, history, fault = committed.control.geometry_screen.phase_history(actor, vehicle.sensor_rows)
    epoch = vehicle.sensor_rows[-1]["time"]
    ages = np.arange(BLOCK + STOP + 1) * committed.shared.DT
    outcome = {"departure_native": departure, "tracking_fault": fault, "fallback": fallback_proof,
               "standalone_brake": None, "motion_and_brake": None, "advance_native": 0,
               "authority": "public_strip", "classification": "technical_censor"}
    if fault is not None:
        return outcome, fallback
    forecast = committed.shared.hull(actor, history, epoch, ages, periodic, policy.union_belief)["periodic_history"]
    if forecast is None:
        return outcome, fallback
    with np.load(controls / f"{departure}_modeled_reference_MODELED_PLAN.npz", allow_pickle=False) as plan:
        if not all(np.array_equal(block, plan[name][:len(ages)]) for name, block in zip(
            ("actor_lower", "actor_upper"), forecast, strict=True,
        )):
            return outcome, fallback
    lo, hi = forecast
    root = fixed.live_origin(vehicle, epoch)
    stop_proof, stop_authority = committed.zero_proof(prod, policy, field, root, (lo[:STOP + 1], hi[:STOP + 1]))
    outcome["standalone_brake"] = stop_proof
    if not stop_proof["admitted"]:
        outcome["classification"] = "safety_refusal"
        return outcome, fallback
    outcome["authority"] = "periodic_standalone_brake"
    expected = expected_proposal(phase, method)
    if query["status"] != "in_domain" or query["command"] != expected["command"]:
        return outcome, stop_authority
    scheduled = np.vstack((np.broadcast_to(query["command"], (BLOCK, 2)), np.zeros((STOP, 2))))
    proof, authority, _ = committed.sequence_proof(fixed, exact, public, policy, field, root, (lo, hi), scheduled)
    outcome["motion_and_brake"] = proof
    if not proof["admitted"]:
        outcome["classification"] = "safety_refusal"
        return outcome, stop_authority
    assert expected["horizons"][str(BLOCK)]["followup_eligible"]
    if proof != expected["horizons"][str(BLOCK)]["proof"]:
        return outcome, stop_authority
    outcome.update(advance_native=BLOCK, authority="periodic_motion_and_brake", classification="committed_block")
    return outcome, authority


def capture(base, label, directory, refuge, setup, task, known, modules, manifest):
    phase, method = ARMS[label]
    driver = modules[0]
    scene = load(EXP / "v2522_heldout_dynamic_zero_admission/run.py")
    comparator, departure, _ = EPISODES[phase]
    vehicle = None
    try:
        screen_worker = load(EXP / "v2598_vertical_equal_native_proposal/run.py", "native_saved_preflight")
        reconstructed, _, _, _, _, _ = screen_worker.restore(phase, prefix.saved_vehicle, exact, modules[1])
        registered_query = expected_proposal(phase, method)
        preflight, _ = decision(reconstructed, setup, modules, refuge, phase, method, registered_query)
        assert preflight["advance_native"] == BLOCK
        driver.pilot.write(directory / "PREFLIGHT.json", {"passed": True, "physical_steps": 0, "decision": preflight})
        vehicle, _ = scene.make_vehicle(driver, directory, task, known)
        assert read(vehicle.out / "SETUP.json") == setup
        with np.load(comparator / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial, initial["state"])

        def match(actual, anchor, count, check_contacts):
            if check_contacts:
                refuge.match_prefix(actual, anchor, count)
            else:
                refuge.reference.verify_prefix(actual, anchor)

        observation = prefix.approach(vehicle, setup, task, modules, refuge, base, phase, directory, match)
        task = read(ROUTE / scope_for(phase) / "TASK.json")
        proposal_task = {key: task[key] for key in ("path", "goal_xy")}
        inputs = directory / "SOLVER/inputs"
        inputs.mkdir(parents=True)
        (inputs / "SETUP.json").write_text(json.dumps(public_setup(setup), sort_keys=True) + "\n")
        view = native.ControllerView(vehicle, vehicle.sensor_rows[-1], inputs)
        sys.path.insert(0, str(driver.OLD))
        query = native.native_query(driver, manifest, method, proposal_task, view, inputs.parent)
        if "command" in query:
            query["command"] = [value if np.isfinite(value) else str(value) for value in query["command"]]
        result, _ = decision(vehicle, setup, modules, refuge, phase, method, query)
        driver.pilot.write(directory / "DECISION.json", {"observation": observation, "query": query, **result})
        move = result["advance_native"]
        distance0, _ = refuge.reference.distance(vehicle, task)
        if move:
            committed.advance(vehicle, np.broadcast_to(query["command"], (move, 2)))
        committed.advance(vehicle, np.zeros((STOP, 2)))
        stats = vehicle.finish()
        steps = departure + move + STOP
        assert steps == stats["fully_recorded_native"] == stats["root_guard_native_count"]
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == steps
        identity = "RESERVED-COMMITMENT-" + label.upper()
        driver.pilot.write(directory / "REPLAY.json", replay)
        driver.pilot.write(directory / "SOURCE_MANIFEST.json", {"remote_source_barrier": True})
        driver.pilot.write(directory / "CAPABILITY_SUMMARY.json", {
            "method": identity, "normal_native": departure + move, "stop_native": STOP,
            "actual_native": steps, "recorded_native": steps, "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "solver_calls": 1,
            "live_sensor_packets": len(vehicle.sensor_rows)})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(directory), identity], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(directory), label], check=True)
        distance, heading = refuge.reference.distance(vehicle, task)
        status = result["classification"]
        if status == "committed_block":
            arrived = distance <= .45 and heading <= .15 and stats["final_translation_speed_m_s"] <= .03
            status = "strict_arrival" if arrived else "other_nonarrival"
        driver.pilot.write(directory / "RESULT.json", {
            "passed": True, "classification": status, "physical_steps": steps, "matched_late_prefix_native": departure,
            "advance_native": move, "stop_native": STOP, "terminal_distance_m": distance,
            "measured_distance_reduction_m": distance0 - distance, "heading_error_rad": heading,
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "bad_contacts": stats["bad_contacts"],
            "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"]})
    except Exception as error:
        if vehicle is not None:
            vehicle.finish()
        driver.pilot.write(directory / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                           "physical_steps": None if vehicle is None else vehicle.count})
        raise


def main():
    label, stage = sys.argv[1:]
    assert label in READY and stage == "capture"
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    phase, _ = ARMS[label]
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    refuge = prefix.refuge_for(phase)
    modules = refuge.reference.modules()
    task_dir = PRIOR / scope_for(phase)
    task, known = (read(task_dir / name) for name in ("TASK.json", "PUBLIC_MAP.json"))
    setup = read(EPISODES[phase][0] / "vehicle/SETUP.json")
    directory = OUT / label / "drive"
    with base.locks():
        manifest = read(OUT / "SOURCE_READBACK.json")["files"]
        for file, sha in manifest.items():
            assert hashlib.sha256((ROOT / file).read_bytes()).hexdigest() == sha, file
        directory.mkdir(parents=True)
        capture(base, label, directory, refuge, setup, task, known, modules, manifest)


if __name__ == "__main__":
    main()
