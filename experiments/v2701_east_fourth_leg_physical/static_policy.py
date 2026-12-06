"""Recreate the third cusp before the first complete fourth-leg reversal."""
import sys

import numpy as np

from dispatch import EXP, PREFIX, PRIOR, load


def load_prefix():
    dispatcher = sys.modules["dispatch"]
    scope = EXP / PREFIX.name
    try:
        sys.modules["dispatch"] = load(scope / "dispatch.py", "phase_v2701_prefix_inputs")
        return load(scope / "static_policy.py", "phase_v2701_prefix_policy")
    finally:
        sys.modules["dispatch"] = dispatcher


old = load_prefix()
common = old.common
STOP, capture_policy = old.STOP, old.capture_policy
frozen_reference, live_query, observation_hash = old.frozen_reference, old.live_query, old.observation_hash


def execute(runner, capture, vehicle, setup, modules, journal, method, query, authority=None):
    import policy

    outcome = old.execute(runner, capture, vehicle, setup, modules, journal, method, query, authority)
    assert outcome["termination"] == "third_leg_cusp_block_complete" and vehicle.count == 17720 and common.stopped(vehicle)
    assert outcome["third_leg_stopped_cusp"]
    previous, old.old.PREFIX = old.old.PREFIX, PREFIX
    try:
        old.old.match_prefix(vehicle, journal)
    finally:
        old.old.PREFIX = previous
    task = runner.read(common.QUALIFICATION / common.KEY / "TASK.json")
    legs = common.route_legs(task)
    before_goal, before_yaw = common.target_for(task, legs[2][2], False)
    assert common.at_target(vehicle.body(), before_goal, before_yaw, .10, .15)
    gear, _, leg = legs[3]
    assert gear == -1
    goal, yaw = common.target_for(task, leg, False)
    closed = runner.read(PREFIX / "rp-ccr/drive/RESULT.json")
    distance, heading = runner.pose(vehicle, before_goal, before_yaw)
    assert distance == closed["third_leg_terminal_distance_m"] and heading == closed["third_leg_heading_error_rad"]
    initial_distance, _ = runner.pose(vehicle, goal, yaw)
    batch = runner.read(PRIOR / "drive/RESULT.json")
    selected = batch["selected"]
    motion = selected["duration"]
    assert motion == 400 and selected["qualified"]
    wanted = np.vstack((np.broadcast_to(selected["command"], (motion, 2)), np.zeros((STOP, 2))))
    fixed, worker = modules[2], runner.worker
    origin = fixed.live_origin(vehicle, vehicle.scan()["time"])
    initial = fixed.rpccr_pose.initial(origin)
    initial["state"][4] = origin["lateral_m_s"]
    public = worker.public_setup(setup)
    field = policy.Gate(public).footprint

    def certify(request):
        predictor = runner.committed.control.predictor(fixed, worker.exact, public, initial)
        return runner.certify(predictor, request, gear, field, policy, public)

    hold, _ = certify(wanted[motion:])
    proof, poses = certify(wanted)
    start = vehicle.count
    with journal.open("a", buffering=1) as stream:
        capture.write(stream, {"kind": "fourth_leg_candidate", "native": start, "duration": motion, "hold": hold, "proof": proof})
        if not hold["admitted"] or not proof["admitted"]:
            outcome.update(classification="safety_refusal", termination="fourth_leg_gate_refused")
        elif hold != batch["hold"] or proof != selected["proof"] or not common.at_target(poses[-1], goal, yaw, .07, .12):
            outcome.update(classification="technical_censor", termination="fourth_leg_certificate_mismatch")
        else:
            if authority is not None:
                authority(start, start + len(wanted), (start, poses, proof))
            runner.committed.advance(vehicle, wanted)
            distance, heading = runner.pose(vehicle, goal, yaw)
            outcome["executed_gears"].append({"gear": -1, "motion_native": motion, "stop_native": STOP})
            outcome["motion_native"] += motion
            outcome.update(physical_steps=vehicle.count, termination="fourth_leg_block_complete",
                           fourth_leg_initial_distance_m=initial_distance, fourth_leg_terminal_distance_m=distance,
                           fourth_leg_heading_error_rad=heading, fourth_leg_stopped_cusp=common.stopped(vehicle) and common.at_target(vehicle.body(), goal, yaw, .10, .15))
        capture.write(stream, {"kind": "terminal", "native": vehicle.count, **outcome})
    return outcome
