"""Use the original native policy on the final leg after an exact prefix."""
import math
import sys

import numpy as np

from dispatch import EXP, PREFIX, load


def load_prefix():
    dispatcher = sys.modules["dispatch"]
    scope = EXP / PREFIX.name
    try:
        sys.modules["dispatch"] = load(scope / "dispatch.py", "phase_v2702_prefix_inputs")
        return load(scope / "static_policy.py", "phase_v2702_prefix_policy")
    finally:
        sys.modules["dispatch"] = dispatcher


old = load_prefix()
common = old.common
STOP, capture_policy = old.STOP, old.capture_policy
frozen_reference, observation_hash = old.frozen_reference, old.observation_hash
live_query = common.live_query


def match_prefix(vehicle, journal):
    verifier = old.old.old
    saved, verifier.PREFIX = verifier.PREFIX, PREFIX
    try:
        verifier.match_prefix(vehicle, journal)
    finally:
        verifier.PREFIX = saved


def execute(runner, capture, vehicle, setup, modules, journal, method, query, authority=None):
    import policy

    outcome = old.execute(runner, capture, vehicle, setup, modules, journal, method, query, authority)
    assert outcome["termination"] == "fourth_leg_block_complete" and vehicle.count == 20320
    assert outcome["fourth_leg_stopped_cusp"] and common.stopped(vehicle)
    match_prefix(vehicle, journal)
    task = runner.read(common.QUALIFICATION / common.KEY / "TASK.json")
    legs = common.route_legs(task)
    before_goal, before_yaw = common.target_for(task, legs[3][2], False)
    assert common.at_target(vehicle.body(), before_goal, before_yaw, .10, .15)
    gear, start, path = legs[4]
    assert gear == 1
    goal, yaw = common.target_for(task, path, True)
    before = math.dist(vehicle.body()[:2], goal)
    fixed, worker = modules[2], runner.worker
    public = worker.public_setup(setup)
    field = policy.Gate(public).footprint
    brake = np.zeros((STOP, 2))

    def check(commands, direction):
        origin = fixed.live_origin(vehicle, vehicle.scan()["time"])
        initial = fixed.rpccr_pose.initial(origin)
        initial["state"][4] = origin["lateral_m_s"]
        predictor = runner.committed.control.predictor(fixed, worker.exact, public, initial)
        proof, poses = runner.certify(predictor, np.vstack((commands, brake)), direction, field, policy, public)
        return vehicle.count, poses, proof

    def move(commands, certificate):
        first, last = vehicle.count, vehicle.count + len(commands)
        origin, poses, proof = certificate
        assert proof["admitted"] and origin <= first < last <= origin + len(poses) - 1
        if authority is not None:
            authority(first, last, certificate)
        runner.committed.advance(vehicle, commands)

    def near(pose):
        return common.at_target(pose, goal, yaw, .34, .15)

    held = check(np.empty((0, 2)), gear)
    with journal.open("a", buffering=1) as stream:
        def emit(row):
            capture.write(stream, {"native": vehicle.count, **row})

        emit({"kind": "final_leg_hold", "gear": gear, "proof": held[2]})
        if not held[2]["admitted"]:
            outcome.update(classification="safety_refusal", termination="final_leg_standalone_brake_refused")
        else:
            reason, classification = "final_leg_predicted_goal", "other_nonarrival"
            cursor, moved = 0, 0
            if not near(held[1][-1]):
                for _ in range(common.DECISIONS):
                    remaining = common.MOTION_CAP - outcome["motion_native"] - moved
                    if remaining < min(common.DURATIONS):
                        reason = "final_leg_motion_budget"
                        break
                    x, y, heading = vehicle.body()[:3]
                    rear = [x - .3 * math.cos(heading), y - .3 * math.sin(heading)]
                    local = path[cursor:cursor + 21, :2]
                    cursor = min(cursor + int(np.argmin(np.linalg.norm(local - rear, axis=1))), len(path) - 2)
                    active = path[cursor:].tolist()
                    route = {**task, "path": active, "leg": active, "cursor": start + cursor, "goal_xy": goal, "goal_yaw": yaw}
                    selected, disposition, failure = common.select(method, query, vehicle, vehicle.sensor_rows[-1], route, gear,
                                                                    remaining, check, near, emit)
                    if selected is None:
                        classification, reason = disposition, failure
                        break
                    commands, held, reaches = selected
                    emit({"kind": "final_leg_motion", "gear": gear, "duration": len(commands), "route_index": start + cursor,
                          "requests_sha256": runner.committed.digest(commands), "proof": held[2]})
                    move(commands, held)
                    moved += len(commands)
                    if reaches:
                        break
                else:
                    reason = "final_leg_decision_budget"
            assert held[0] + len(held[1]) - 1 == vehicle.count + STOP
            emit({"kind": "final_leg_stop", "gear": gear, "duration": STOP})
            move(brake, held)
            outcome["executed_gears"].append({"gear": gear, "motion_native": moved, "stop_native": STOP})
            outcome["motion_native"] += moved
            outcome.update(classification=classification, termination=reason)
        outcome.update(physical_steps=vehicle.count, final_leg_initial_distance_m=before)
        emit({"kind": "terminal", **outcome})
    return outcome
