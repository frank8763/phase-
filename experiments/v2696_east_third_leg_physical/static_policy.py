"""Recreate the archived cusp and verify the first legal forward commitment."""
import gzip
import json
import math
import sys

import numpy as np

from dispatch import EXP, PREFIX, PRIOR, load


def load_prefix():
    dispatcher = sys.modules["dispatch"]
    scope = EXP / PREFIX.name
    try:
        sys.modules["dispatch"] = load(scope / "dispatch.py", "phase_v2696_prefix_inputs")
        return load(scope / "static_policy.py", "phase_v2696_prefix_policy")
    finally:
        sys.modules["dispatch"] = dispatcher


old = load_prefix()
common = old.common
STOP, capture_policy = old.STOP, old.capture_policy
frozen_reference, live_query, observation_hash = old.frozen_reference, old.live_query, old.observation_hash


def match_prefix(vehicle, journal):
    evidence = PREFIX / "rp-ccr/drive"
    assert journal.read_bytes() == (evidence / "SIGNED_BLOCKS.jsonl").read_bytes()
    folder = evidence / "vehicle"
    with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as reference:
        for name in reference.files:
            actual = vehicle.trace[name][:vehicle.count] if hasattr(vehicle, "trace") else np.asarray([row[name] for row in vehicle.rows])
            assert np.array_equal(reference[name], actual), name
    with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
        assert vehicle.sensor_rows == json.load(stream)
    expected = json.loads((folder / "BODY_COMMANDS.json").read_text())
    actual = json.loads(json.dumps(vehicle.commands[:vehicle.count]))
    assert old.old.recovery.command_values(expected) == old.old.recovery.command_values(actual)
    if hasattr(vehicle, "contacts"):
        with gzip.open(folder / "CONTACTS.json.gz", "rt") as stream:
            assert json.load(stream) == json.loads(json.dumps(vehicle.contacts))


def execute(runner, capture, vehicle, setup, modules, journal, method, query, authority=None):
    import policy

    outcome = old.execute(runner, capture, vehicle, setup, modules, journal, method, query, authority)
    assert outcome["termination"] == "short_arc_complete" and vehicle.count == 10320 and common.stopped(vehicle)
    match_prefix(vehicle, journal)
    task = runner.read(common.QUALIFICATION / common.KEY / "TASK.json")
    legs = common.route_legs(task)
    before_goal, before_yaw = common.target_for(task, legs[1][2], False)
    assert common.at_target(vehicle.body(), before_goal, before_yaw, .10, .15)
    gear, _, leg = legs[2]
    assert gear == 1
    goal, yaw = common.target_for(task, leg, False)
    before = math.dist(vehicle.body()[:2], goal)
    pack = runner.read(PRIOR / "drive/RESULT.json")
    selected = pack["selected"]
    motion = selected["duration"]
    assert motion == 2600 and selected["eligible"]
    command = common.signed_prefix(pack["reply"]["profile"], 1, motion)
    assert command.shape == (motion, 2) and np.all(command[:, 0] > 0.)
    wanted = np.vstack((command, np.zeros((STOP, 2))))
    fixed, worker = modules[2], runner.worker
    origin = fixed.live_origin(vehicle, vehicle.scan()["time"])
    initial = fixed.rpccr_pose.initial(origin)
    initial["state"][4] = origin["lateral_m_s"]
    public = worker.public_setup(setup)
    field = policy.Gate(public).footprint

    def certificate(request):
        predictor = runner.committed.control.predictor(fixed, worker.exact, public, initial)
        return runner.certify(predictor, request, 1, field, policy, public)

    hold, _ = certificate(wanted[motion:])
    proof, poses = certificate(wanted)
    start = vehicle.count
    with journal.open("a", buffering=1) as stream:
        capture.write(stream, {"kind": "third_leg_candidate", "native": start, "duration": motion, "hold": hold, "proof": proof})
        if not hold["admitted"] or not proof["admitted"]:
            outcome.update(classification="safety_refusal", termination="third_leg_gate_refused")
        elif hold != pack["hold"] or proof != selected["proof"]:
            outcome.update(classification="technical_censor", termination="third_leg_certificate_mismatch")
        else:
            if authority is not None:
                authority(start, start + len(wanted), (start, poses, proof))
            runner.committed.advance(vehicle, wanted)
            distance, heading = runner.pose(vehicle, goal, yaw)
            outcome["executed_gears"].append({"gear": 1, "motion_native": motion, "stop_native": STOP})
            outcome["motion_native"] += motion
            outcome.update(physical_steps=vehicle.count, termination="third_leg_block_complete",
                           third_leg_initial_distance_m=before, third_leg_terminal_distance_m=distance,
                           third_leg_heading_error_rad=heading,
                           third_leg_stopped_cusp=common.stopped(vehicle) and common.at_target(vehicle.body(), goal, yaw, .10, .15))
        capture.write(stream, {"kind": "terminal", "native": vehicle.count, **outcome})
    return outcome
