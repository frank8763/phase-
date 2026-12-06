"""Apply a shared signed-leg and brake contract to all four proposals."""
import math

import numpy as np

from dispatch import EXP, KEY, QUALIFICATION, load


base = load(EXP / "v2678_prospective_static_four_methods/static_policy.py", "phase_v2685_static_base_policy")
STOP, DURATIONS = base.STOP, base.DURATIONS
MOTION_CAP, DECISIONS = base.MOTION_CAP, base.DECISIONS
frozen_reference = base.frozen_reference
live_query = base.live_query
observation_hash = base.observation_hash
capture_policy = base.capture_policy


def route_legs(task):
    path = np.asarray(task["signed_path"], dtype=np.float64)
    cuts = [0, *(np.flatnonzero(np.diff(path[1:, 3])) + 1), len(path) - 1]
    legs = []
    for start, end in zip(cuts[:-1], cuts[1:]):
        gear = int(path[start + 1, 3])
        assert gear in (-1, 1) and np.all(path[start + 1:end + 1, 3] == gear)
        legs.append((gear, int(start), path[start:end + 1, :3]))
    return legs


def signed_prefix(response, gear, cap):
    """Decode the original action indices with the archived physical units."""
    speed = .08 if gear > 0 else -.03
    angles = np.linspace(-math.atan(.6 / 1.32), math.atan(.6 / 1.32), 5)
    commands = []
    for action, count, _ in response["actions"]:
        assert 0 <= action <= 10 and count > 0
        if action == 10 or (action < 5) != (gear > 0):
            break
        commands.extend([(speed, speed * math.tan(angles[action % 5]) / .6)] * min(count, cap - len(commands)))
        if len(commands) == cap:
            break
    return np.asarray(commands, dtype=np.float64)


def proposal_commands(method, reply, gear, cap):
    if method == "RP-CCR":
        profile = reply.get("profile")
        if profile is None or profile["code"] == 5:
            return None
        return signed_prefix(profile, gear, cap)
    if reply.get("technical_error") or reply.get("status") is None:
        return None
    pair = reply.get("command")
    if reply["status"] != 0 or not pair or not all(map(math.isfinite, pair)):
        return np.empty((0, 2))
    speed, rate = pair
    if not (.005 <= gear * speed <= .10000001 and abs(rate) <= abs(speed) / 1.32 + 1e-8):
        return np.empty((0, 2))
    speed = math.copysign(min(.1, abs(speed)), speed)
    rate = float(np.clip(rate, -abs(speed) / 1.32, abs(speed) / 1.32))
    return np.broadcast_to((speed, rate), (cap, 2))


def target_for(task, path, final):
    if final:
        return (task["goal_xy"], task["goal_yaw"])
    x, y, yaw = path[-1]
    return ([float(x + .3 * np.cos(yaw)), float(y + .3 * np.sin(yaw))], float(yaw))


def at_target(pose, goal, yaw, position, angle):
    return bool(math.dist(pose[:2], goal) <= position and abs(math.remainder(pose[2] - yaw, math.tau)) <= angle)


def stopped(vehicle):
    return (np.linalg.norm(vehicle.d.qvel[:2]) <= .003 and abs(vehicle.d.qvel[5]) <= .003
            and np.max(abs(vehicle.adapter.last[2:])) <= 1e-10)


def select(method, query, vehicle, packet, task, gear, remaining, check, near, emit):
    cap = min(DURATIONS[0], remaining)
    finite, refused = False, False
    for attempt in range(12 if method == "MPPI" else 1):
        reply = query(vehicle, packet, task, attempt)
        commands = proposal_commands(method, reply, gear, cap)
        if commands is None:
            continue
        finite = True
        current = math.dist(vehicle.body()[:2], task["goal_xy"])
        for duration in DURATIONS:
            if duration > len(commands):
                continue
            try:
                certificate = check(commands[:duration], gear)
            except (AssertionError, RuntimeError, ValueError) as error:
                emit({"kind": "proof_error", "attempt": attempt, "error": f"{type(error).__name__}: {error}"})
                return None, "technical_censor", "candidate_proof_error"
            _, poses, proof = certificate
            progress = current - math.dist(poses[-1, :2], task["goal_xy"])
            reaches = near(poses[-1])
            advances = reaches or progress >= .005
            emit({"kind": "candidate", "attempt": attempt, "duration": duration, "progress_m": progress,
                  "predicted_target": reaches, "proof": proof})
            refused |= advances and not proof["admitted"]
            if advances and proof["admitted"]:
                return (commands[:duration], certificate, reaches), None, None
    if refused:
        return None, "safety_refusal", "no_certified_signed_progress"
    if finite:
        return None, "other_nonarrival", "no_signed_progress_reply"
    return None, "technical_censor", "no_finite_native_reply"


def execute(runner, capture, vehicle, setup, modules, journal, method, query, authority=None):
    import policy

    worker, fixed = runner.worker, modules[2]
    committed, brake = worker.committed, np.zeros((STOP, 2))
    public = worker.public_setup(setup)
    field = policy.Gate(public).footprint
    task = runner.read(QUALIFICATION / KEY / "TASK.json")
    legs = route_legs(task)
    assert len(legs) == 5
    committed.reference.scan(vehicle)

    def check(commands, gear):
        origin = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
        initial = fixed.rpccr_pose.initial(origin)
        initial["state"][4] = origin["lateral_m_s"]
        predictor = committed.control.predictor(fixed, worker.exact, public, initial)
        proof, poses = runner.certify(predictor, np.vstack((commands, brake)), gear, field, policy, public)
        return vehicle.count, poses, proof

    def move(commands, certificate):
        start, end = vehicle.count, vehicle.count + len(commands)
        origin, poses, proof = certificate
        assert proof["admitted"] and origin <= start < end <= origin + len(poses) - 1
        if authority is not None:
            authority(start, end, certificate)
        committed.advance(vehicle, commands)

    total, completed = 0, []
    status, reason = "other_nonarrival", "schedule_complete"
    with journal.open("x", buffering=1) as stream:
        def emit(row):
            capture.write(stream, {"native": vehicle.count, **row})

        for index, (gear, start, path) in enumerate(legs):
            final = index == len(legs) - 1
            goal, yaw = target_for(task, path, final)
            if not stopped(vehicle):
                status, reason = "safety_refusal", "gear_interlock_refused"
                break
            held = check(np.empty((0, 2)), gear)
            emit({"kind": "hold", "gear": gear, "proof": held[2]})
            if not held[2]["admitted"]:
                assert completed, "Initial complete brake certificate refused"
                status, reason = "safety_refusal", "standalone_brake_refused"
                break

            def near(pose):
                return at_target(pose, goal, yaw, .34 if final else .07, .15 if final else .12)

            cursor, moved = 0, 0
            if not near(held[1][-1]):
                for _ in range(DECISIONS):
                    remaining = MOTION_CAP - total - moved
                    if remaining < min(DURATIONS):
                        status, reason = "other_nonarrival", "motion_budget"
                        break
                    x, y, heading = vehicle.body()[:3]
                    rear = [x - .3 * math.cos(heading), y - .3 * math.sin(heading)]
                    local = path[cursor:cursor + 21, :2]
                    cursor = min(cursor + int(np.argmin(np.linalg.norm(local - rear, axis=1))), len(path) - 2)
                    active = path[cursor:].tolist()
                    route = {**task, "path": active, "leg": active, "cursor": start + cursor, "goal_xy": goal, "goal_yaw": yaw}
                    selected, classified, failure = select(method, query, vehicle, vehicle.sensor_rows[-1], route, gear,
                                                            remaining, check, near, emit)
                    if selected is None:
                        status, reason = classified, failure
                        break
                    commands, held, reaches = selected
                    emit({"kind": "motion", "gear": gear, "duration": len(commands), "route_index": start + cursor,
                          "requests_sha256": committed.digest(commands), "proof": held[2]})
                    move(commands, held)
                    moved += len(commands)
                    if reaches:
                        break
                else:
                    status, reason = "other_nonarrival", "gear_decision_budget"

            assert held[0] + len(held[1]) - 1 == vehicle.count + STOP
            emit({"kind": "stop", "gear": gear, "duration": STOP})
            move(brake, held)
            total += moved
            completed.append({"gear": gear, "motion_native": moved, "stop_native": STOP})
            if reason != "schedule_complete":
                break
            if not final and not at_target(vehicle.body(), goal, yaw, .10, .15):
                reason = "stopped_outside_cusp_pose"
                break
        outcome = {"classification": status, "termination": reason, "motion_native": total,
                   "executed_gears": completed, "stop_native": STOP, "physical_steps": vehicle.count}
        emit({"kind": "terminal", **outcome})
    return outcome
