"""Reproduce the closed cusp prefix, then verify and apply one short block."""
import gzip
import json

import numpy as np

from dispatch import BASE_AUDIT, BASE_CAPTURE, EXP, PRIOR, RUNS, load


source = EXP / BASE_CAPTURE.name
old = load(source / "static_policy.py", "phase_v2694_frozen_capture_policy")
old.recovery.old.PRIOR = RUNS / "v2688_signed_cusp_postbrake"
common = old.recovery.old.base
STOP, capture_policy = old.STOP, old.capture_policy
frozen_reference, live_query, observation_hash = old.frozen_reference, old.live_query, old.observation_hash
original = BASE_CAPTURE / "rp-ccr/drive"


def compare_prefix(vehicle, journal):
    assert journal.read_bytes() == (original / "SIGNED_BLOCKS.jsonl").read_bytes()
    folder = original / "vehicle"
    with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as reference:
        for name in reference.files:
            values = vehicle.trace[name][:vehicle.count] if hasattr(vehicle, "trace") else np.asarray([row[name] for row in vehicle.rows])
            assert np.array_equal(reference[name], values), name
    with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    index, = [i for i, (a, b) in enumerate(zip(scans[:-1], scans[1:])) if a["native_tick"] == b["native_tick"]]
    assert scans[index] == scans[index + 1] and scans[index]["native_tick"] == 5440
    assert vehicle.sensor_rows == [*scans[:index + 1], *scans[index + 2:]]
    recorded = json.loads((folder / "BODY_COMMANDS.json").read_text())
    actual = json.loads(json.dumps(vehicle.commands[:vehicle.count]))
    assert old.recovery.command_values(recorded) == old.recovery.command_values(actual)
    if hasattr(vehicle, "contacts"):
        with gzip.open(folder / "CONTACTS.json.gz", "rt") as stream:
            assert json.load(stream) == json.loads(json.dumps(vehicle.contacts))


def execute(runner, capture, vehicle, setup, modules, journal, method, query, authority=None):
    import policy

    scan = vehicle.scan

    def current_scan():
        if vehicle.sensor_rows and vehicle.sensor_rows[-1]["native_tick"] == vehicle.count:
            return vehicle.sensor_rows[-1]
        return scan()

    vehicle.scan = current_scan
    outcome = old.execute(runner, capture, vehicle, setup, modules, journal, method, query, authority)
    assert outcome["termination"] == "postbrake_continuation_complete" and vehicle.count == 8040 and common.stopped(vehicle)
    compare_prefix(vehicle, journal)
    expected = runner.read(BASE_AUDIT / "drive/RESULT.json")["cusp_pose"][str(vehicle.count)]
    task = runner.read(common.QUALIFICATION / common.KEY / "TASK.json")
    _, _, route = common.route_legs(task)[1]
    goal, yaw = common.target_for(task, route, False)
    distance, heading = runner.pose(vehicle, goal, yaw)
    assert distance == expected["distance_m"] and heading == expected["heading_error_rad"]
    selected = runner.read(PRIOR / "drive/RESULT.json")["selected"]
    assert selected["qualified"] and selected["duration"] == 80
    wanted = np.vstack((np.broadcast_to(selected["command"], (80, 2)), np.zeros((STOP, 2))))
    fixed, worker = modules[2], runner.worker
    origin = fixed.live_origin(vehicle, current_scan()["time"])
    initial = fixed.rpccr_pose.initial(origin)
    initial["state"][4] = origin["lateral_m_s"]
    public = worker.public_setup(setup)
    predictor = runner.committed.control.predictor(fixed, worker.exact, public, initial)
    proof, poses = runner.certify(predictor, wanted, -1, policy.Gate(public).footprint, policy, public)
    tick = vehicle.count
    with journal.open("a", buffering=1) as stream:
        capture.write(stream, {"kind": "short_arc", "native": tick, "duration": 80, "proof": proof})
        if not proof["admitted"]:
            outcome.update(classification="safety_refusal", termination="short_arc_gate_refused")
        elif proof != selected["proof"] or not common.at_target(poses[-1], goal, yaw, .07, .12):
            outcome.update(classification="technical_censor", termination="short_arc_certificate_mismatch")
        else:
            if authority is not None:
                authority(tick, tick + len(wanted), (tick, poses, proof))
            runner.committed.advance(vehicle, wanted)
            outcome["executed_gears"].append({"gear": -1, "motion_native": 80, "stop_native": STOP})
            outcome["motion_native"] += 80
            outcome.update(physical_steps=vehicle.count, termination="short_arc_complete")
        capture.write(stream, {"kind": "terminal", "native": vehicle.count, **outcome})
    return outcome
