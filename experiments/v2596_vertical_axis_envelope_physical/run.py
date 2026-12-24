"""Reproduce the certified approach and test the original axis envelope live."""
import gzip
import hashlib
import json
import os
import subprocess
import sys

import numpy as np

from dispatch import BLOCK, EPISODES, EXP, HERE, OUT, PRIOR, REFERENCE, REFUGES, ROOT, ROOT_NATIVE, STOP, STOPPED, load, saved, scope_for


committed = load(EXP / "v2567_vertical_east_committed_suffix/run.py", "axis_envelope_commitment")
exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
saved_vehicle = load(EXP / "v2352_online_entry_trace_validation/screen.py")


def read(path):
    return json.loads(path.read_bytes())


def unpack(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def refuge_for(phase):
    name = {"east": REFUGES["east"].name, "west": REFUGES["west"].name}[phase]
    refuge = load(EXP / name / "run.py", f"axis_envelope_{phase}_approach")
    refuge.KEY = scope_for(phase)
    refuge.EXTENSIONS = {"east": 2, "west": 0}[phase]
    return refuge


def recorded_vehicle(folder, setup, dense):
    with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as archive, np.load(
        folder / "INITIAL_STATE.npz", allow_pickle=False,
    ) as initial:
        trace, state = dict(archive), initial["state"]
    packets = unpack(folder / "SENSORS.json.gz")
    commands = read(folder / "BODY_COMMANDS.json")
    contacts = unpack(folder / "CONTACTS.json.gz")
    vehicle = saved_vehicle.SavedVehicle(trace, state, packets, commands, setup)
    vehicle.adapter = exact.exact_adapter(dense.ref, setup)
    return vehicle, trace, state, packets, commands, contacts


def match_recorded(vehicle, trace, contacts, anchor, native, check_contacts):
    assert vehicle.count == native
    with np.load(anchor / "NATIVE_TRACE.npz", allow_pickle=False) as old:
        assert all(np.array_equal(trace[name][:native], old[name][:native]) for name in old.files)
    assert vehicle.sensor_rows == unpack(anchor / "SENSORS.json.gz")[:native // 5 + 1]
    if check_contacts:
        assert contacts[:native + 1] == unpack(anchor / "CONTACTS.json.gz")[:native + 1]


def approach(vehicle, setup, task, modules, refuge, base, phase, output, match, authority=None):
    _, _, fixed, _ = modules
    key = scope_for(phase)
    comparator, departure, _ = EPISODES[phase]
    measured = REFUGES[phase] / key / "drive"
    old_approach = REFERENCE / key / "drive/vehicle"
    old_wait = PRIOR / key / "REFERENCE/drive/vehicle"
    prefix = refuge.execute(vehicle, setup, task, modules, base, output,
                            lambda actual: match(actual, old_approach, ROOT_NATIVE, True),
                            lambda actual: match(actual, old_wait, STOP, False), authority)
    stopped = STOPPED[phase]
    assert prefix["actual_native"] == vehicle.count == stopped
    assert prefix["complete_refuge_brakes"] == refuge.EXTENSIONS + 1
    match(vehicle, measured / "vehicle", stopped, True)
    for name in ("APPROACH_CERTIFICATES.jsonl", "REFUGE_CERTIFICATES.jsonl"):
        assert (output / name).read_bytes() == (comparator / name).read_bytes(), name
    import policy

    prod, field = fixed.ProductionGate(setup), policy.Gate(setup).footprint
    hold, certificate = refuge.stop_certificate(fixed, prod, policy, field, vehicle)
    archived, = [row["proof"] for line in (comparator / "SEGMENTS.jsonl").read_text().splitlines()
                 if (row := json.loads(line)).get("kind") == "OBSERVATION"]
    assert hold == archived and hold["admitted"]
    if authority is not None:
        authority(stopped, departure, certificate)
    refuge.reference.advance(vehicle, departure, (0., 0.))
    refuge.reference.scan(vehicle)
    match(vehicle, comparator / "vehicle", departure, True)
    return hold


def decision(vehicle, setup, modules, refuge, phase):
    _, dense, fixed, _ = modules
    import policy

    _, departure, plan_scope = EPISODES[phase]
    assert vehicle.count == departure
    with np.load(plan_scope / f"{departure}_modeled_reference_MODELED_PLAN.npz", allow_pickle=False) as plan:
        requests = plan["requests"][:BLOCK]
        modeled_states = plan["states"][:BLOCK + 1]
    assert requests.shape == (BLOCK, 2)
    public = {key: setup[key] for key in ("known", "actuator_ids", "limits", "slew_per_second", "dt")}
    prod, field = fixed.ProductionGate(public), policy.Gate(public).footprint
    fallback_proof, fallback = refuge.stop_certificate(fixed, prod, policy, field, vehicle)
    assert fallback_proof["admitted"]
    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    first, _, fault = committed.control.geometry_screen.phase_history(actor, vehicle.sensor_rows)
    epoch = vehicle.sensor_rows[-1]["time"]
    ages = np.arange(BLOCK + STOP + 1) * committed.shared.DT
    bounds = None
    if first is not None and fault is None:
        bounds = committed.shared.hull(actor, (), epoch, ages, None, policy.union_belief)["axis_cells"]
    result = {"departure_native": departure, "first_track_native": first, "tracking_fault": fault,
              "axis_brake": None, "axis_motion_and_brake": None, "original_screen_exact": False,
              "public_fallback": fallback_proof, "executed_authority": "public_strip"}
    if bounds is None:
        return result, fallback, None
    lo, hi = bounds
    root = fixed.live_origin(vehicle, epoch)
    brake, certificate = committed.zero_proof(prod, policy, field, root, (lo[:STOP + 1], hi[:STOP + 1]))
    scheduled = np.vstack((requests, np.zeros((STOP, 2))))
    proposal, _, states = committed.sequence_proof(fixed, exact, public, policy, field, root, (lo, hi), scheduled)
    expected = read(saved.OUT / "drive/RESULT.json")["phases"][phase]["blocks"][0]["envelopes"]["axis_cells"]
    identical = brake == expected["standalone_brake"] and proposal == expected["motion_and_brake"]
    model_matches = np.allclose(states[:BLOCK + 1], modeled_states, rtol=0., atol=1e-8)
    result.update(axis_brake=brake, axis_motion_and_brake=proposal, original_screen_exact=identical,
                  modeled_control_matches=model_matches)
    if brake["admitted"]:
        result["executed_authority"] = "axis_cells"
        return result, certificate, bounds
    return result, fallback, bounds


def expected_refusal(outcome):
    return (outcome["original_screen_exact"] and outcome["modeled_control_matches"]
            and outcome["axis_brake"]["admitted"] and not outcome["axis_motion_and_brake"]["admitted"])


def preflight(base, phase, drive, refuge, setup, task, modules):
    comparator, _, _ = EPISODES[phase]
    vehicle, trace, _, _, _, contacts = recorded_vehicle(comparator / "vehicle", setup, modules[1])
    approach(vehicle, setup, task, modules, refuge, base, phase, drive,
             lambda *args: match_recorded(args[0], trace, contacts, *args[1:]))
    outcome, _, _ = decision(vehicle, setup, modules, refuge, phase)
    assert expected_refusal(outcome)
    assert vehicle.maximum_ctrl_error <= 1e-8
    modules[0].pilot.write(drive / "RESULT.json", {
        "passed": True, "decision": outcome, "physical_steps": 0,
        "actuator_reconstruction_error": vehicle.maximum_ctrl_error})


def capture(base, phase, drive, refuge, setup, task, known, modules):
    driver = modules[0]
    scene = load(EXP / "v2522_heldout_dynamic_zero_admission/run.py")
    comparator, departure, _ = EPISODES[phase]
    vehicle = None
    try:
        vehicle, _ = scene.make_vehicle(driver, drive, task, known)
        assert read(vehicle.out / "SETUP.json") == setup
        with np.load(comparator / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial, initial["state"])

        def match(actual, anchor, native, check_contacts):
            if check_contacts:
                refuge.match_prefix(actual, anchor, native)
            else:
                refuge.reference.verify_prefix(actual, anchor)

        observation = approach(vehicle, setup, task, modules, refuge, base, phase, drive, match)
        outcome, _, _ = decision(vehicle, setup, modules, refuge, phase)
        driver.pilot.write(drive / "DECISION.json", {"observation": observation, **outcome})
        committed.advance(vehicle, np.zeros((STOP, 2)))
        stats = vehicle.finish()
        native = departure + STOP
        assert native == vehicle.count == stats["fully_recorded_native"] == stats["root_guard_native_count"]
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == native
        method = f"VERTICAL-{phase.upper()}-AXIS-CELL-ENVELOPE"
        driver.pilot.write(drive / "REPLAY.json", replay)
        driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True})
        driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
            "method": method, "normal_native": departure, "stop_native": STOP, "actual_native": native,
            "recorded_native": native, "bad_contacts": stats["bad_contacts"],
            "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": 2})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), phase], check=True)
        distance, heading = refuge.reference.distance(vehicle, task)
        classification = "technical_censor"
        if expected_refusal(outcome):
            arrived = distance <= .45 and heading <= .15 and stats["final_translation_speed_m_s"] <= .03
            classification = "strict_arrival" if arrived else "safety_refusal"
        driver.pilot.write(drive / "RESULT.json", {
            "passed": True, "classification": classification, "physical_steps": native,
            "matched_late_prefix_native": departure, "additional_moving_native": 0, "stop_native": STOP,
            "terminal_distance_m": distance, "heading_error_rad": heading,
            "minimum_clearance_m": stats["minimum_actual_clearance_m"], "bad_contacts": stats["bad_contacts"],
            "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"]})
    except Exception as error:
        if vehicle is not None:
            vehicle.finish()
        driver.pilot.write(drive / "FAILURE.json", {"error": f"{type(error).__name__}: {error}",
                           "physical_steps": None if vehicle is None else vehicle.count})
        raise


def main():
    phase, stage = sys.argv[1:]
    assert phase in EPISODES and stage in ("preflight", "capture")
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    refuge = refuge_for(phase)
    modules = refuge.reference.modules()
    folder = PRIOR / scope_for(phase)
    task, known = (read(folder / name) for name in ("TASK.json", "PUBLIC_MAP.json"))
    setup = read(EPISODES[phase][0] / "vehicle/SETUP.json")
    drive = OUT / phase / ("drive" if stage == "capture" else stage)
    with base.locks():
        for file, sha in read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / file).read_bytes()).hexdigest() == sha, file
        drive.mkdir(parents=True)
        if stage == "preflight":
            preflight(base, phase, drive, refuge, setup, task, modules)
        else:
            capture(base, phase, drive, refuge, setup, task, known, modules)


if __name__ == "__main__":
    main()
