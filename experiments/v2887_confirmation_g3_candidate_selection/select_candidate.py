"""Select the first common-duration command with a complete safe stop."""

import math

import numpy as np

from experiments.v2884_confirmation_g3_episode_contract.drive import Proposal
from experiments.v2884_confirmation_g3_episode_contract.episode import DURATIONS, STOP_TICKS


def profile_requests(reply):
    if reply.get("code") not in (0, 4):
        return np.empty((0, 2))
    target = np.linspace(-math.atan(.6 / 1.32), math.atan(.6 / 1.32), 5)
    requests = []
    for action, repeat, _ in reply["actions"]:
        if action >= 5:
            break
        if not 0 <= action < len(target) or repeat <= 0:
            raise ValueError("Invalid production RP-CCR action profile")
        count = min(repeat, DURATIONS[0] - len(requests))
        requests.extend([[.08, .08 * math.tan(target[action]) / .6]] * count)
        if len(requests) == DURATIONS[0]:
            break
    return np.asarray(requests, dtype=float).reshape(-1, 2)


def single_request(method, reply):
    command = reply.get("command")
    if reply.get("status") != 0 or command is None:
        return np.empty((0, 2))
    speed, yaw = command
    if not math.isfinite(speed) or not math.isfinite(yaw):
        raise ValueError("Successful native reply contains a nonfinite command")
    tolerance = 1e-8 if method == "MPPI" else 1e-12
    speed_limit = .1 + (1e-8 if method == "MPPI" else 0.)
    if not .005 <= speed <= speed_limit or abs(yaw) > speed / 1.32 + tolerance:
        return np.empty((0, 2))
    if method == "MPPI":
        speed = min(.1, speed)
        yaw = max(-speed / 1.32, min(yaw, speed / 1.32))
    return np.tile([speed, yaw], (DURATIONS[0], 1))


def choose(method, reply, root, goal, remaining, certify, budget, emit):
    budget.remaining()
    if method in ("RP-CCR", "RP-CCR-AXIS"):
        if reply.get("code") == 5 or "technical_error" in reply:
            return Proposal("technical_censor", 1, ())
        requests = profile_requests(reply)
    else:
        if "technical_error" in reply:
            return Proposal("technical_censor", reply.get("solver_calls", 0), ())
        requests = single_request(method, reply)
    tried, obstructed = [], False
    distance = math.dist(root["body"][:2], goal)
    stop = np.zeros((STOP_TICKS, 2))
    for duration in DURATIONS:
        if duration > min(remaining, len(requests)):
            continue
        commands = np.vstack((requests[:duration], stop))
        proof, pose = certify(commands, budget)
        budget.remaining()
        tried.append(duration)
        progress = distance - math.dist(pose[:2], goal)
        emit({"motion_ticks": duration, "progress_m": progress, "proof": proof})
        if progress >= .005:
            if proof["admitted"]:
                return Proposal("forward", 1, tuple(tried), requests[:duration], proof)
            obstructed = True
    return Proposal("safety_refusal" if obstructed else "bounded_nonarrival", 1, tuple(tried))
