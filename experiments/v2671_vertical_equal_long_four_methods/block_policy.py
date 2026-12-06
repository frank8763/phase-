"""Use the audited physical runner with a wider common block schedule."""
import math
import sys

import numpy as np

from dispatch import ENTRY, EXP, HERE, ORIGINAL, OUT, load


DURATIONS = (3400, 2600, 2100, 1600, 800, 400, 160, 80, 5)
STOP = 2200


def scoped(folder, filename, name):
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(folder / "dispatch.py", name + "_dispatch")
        return load(folder / filename, name)
    finally:
        sys.modules["dispatch"] = previous


def profile_prefix(response):
    cap = math.atan(.6 / 1.32)
    targets = np.linspace(-cap, cap, 5)
    requests = []
    for action, length, _ in response["actions"]:
        if action >= 5:
            break
        assert 0 <= action < 5 and length > 0
        turn = .08 * math.tan(targets[action]) / .6
        requests.extend([(.08, turn)] * min(length, DURATIONS[0] - len(requests)))
        if len(requests) == DURATIONS[0]:
            break
    return np.asarray(requests, dtype=np.float64)


def select_profile(capture, query, vehicle, task, packet, origin, bounds, worker, fixed, policy, field, public,
                   remaining, stream):
    response = query(vehicle, packet, task, 0)
    if "technical_error" in response or "profile" not in response:
        return None, "technical_censor", "rpccr_proposal_error"
    profile = response["profile"]
    if profile["code"] == 5:
        return None, "technical_censor", "rpccr_native_wall_exception"
    prefix = profile_prefix(profile)
    distance = math.dist(vehicle.body()[:2], task["goal_xy"])
    prediction_refused = False
    for length in DURATIONS:
        if length > min(len(prefix), remaining):
            continue
        requests = np.vstack((prefix[:length], np.zeros((STOP, 2))))
        count = len(requests) + 1
        try:
            proof, authority, predicted = worker.committed.sequence_proof(
                fixed, worker.exact, public, policy, field, origin, (bounds[0][:count], bounds[1][:count]), requests)
        except (AssertionError, RuntimeError, ValueError) as error:
            capture.write(stream, {"kind": "proof_error", "attempt": 0, "native": vehicle.count,
                                   "error": f"{type(error).__name__}: {error}"})
            return None, "technical_censor", "candidate_proof_error"
        progress = distance - math.dist(predicted[-1, :2], task["goal_xy"])
        terminal = capture.pose_reached(predicted[-1], task)
        evidence = {"attempt": 0, "motion_native": length, "requests_sha256": worker.committed.digest(requests),
                    "goal_progress_m": progress, "predicted_goal": terminal, "proof": proof}
        capture.write(stream, {"kind": "candidate", "native": vehicle.count, **evidence})
        prediction_refused |= not proof["admitted"] and progress >= .005
        if proof["admitted"] and progress >= .005:
            return (evidence, authority, requests[:length]), None, None
    if prediction_refused:
        return None, "safety_refusal", "no_admitted_rpccr_profile"
    return None, "other_nonarrival", "no_forward_progress_profile"


def capture_policy():
    capture = scoped(EXP / ORIGINAL.name, "run.py", "phase_v2671_original_capture")
    capture.DURATIONS, capture.DECISION_CAP = DURATIONS, 24
    capture.OUT, capture.HERE = OUT, HERE
    original_select = capture.select

    def select(query, method, vehicle, task, packet, origin, bounds, worker, fixed, policy, field, public, remaining, stream):
        if method == "RP-CCR":
            return select_profile(capture, query, vehicle, task, packet, origin, bounds, worker, fixed, policy, field,
                                  public, remaining, stream)
        return original_select(query, method, vehicle, task, packet, origin, bounds, worker, fixed, policy, field,
                               public, remaining, stream)

    capture.select = select
    return capture


def enable_rpccr(capture):
    original = capture.capture
    old_live_query = capture.live_query

    def capture_one(drive, phase, method, runner, modules, manifest):
        if method == "RP-CCR":
            proposer = scoped(EXP / ENTRY.name, "run.py", "phase_v2671_production_entry")
            fixed = modules[2]
            import rpccr_planner

            native = proposer.library(proposer.PROPOSER)
            p = rpccr_planner.PARAMETERS
            params = np.asarray([p["gain_a"], p["steering_rate_b"], *p["steering_discrete"], *p["speed_discrete"],
                                 *p["lateral_discrete"], p["curvature_speed_coefficient"]])

            def live_query(driver, name, public, source, directory):
                assert name == "RP-CCR"
                limits, rates = np.asarray(public["limits"]), np.asarray(public["slew_per_second"])

                def solve(vehicle, packet, task):
                    try:
                        origin = fixed.live_origin(vehicle, packet["time"])
                        initial = fixed.rpccr_pose.initial(origin)
                        initial["state"][4] = origin["lateral_m_s"]
                        state = np.ascontiguousarray(initial["state"], dtype=np.float64)
                        memory = np.r_[initial["last_ctrl"], initial["integral"]]
                        return {"profile": proposer.propose(native, public, task, origin, state, memory, limits,
                                                            rates, params)}
                    except (AssertionError, RuntimeError, ValueError) as error:
                        return {"technical_error": f"{type(error).__name__}: {error}"}

                return solve

            capture.live_query = live_query
        try:
            return original(drive, phase, method, runner, modules, manifest)
        finally:
            capture.live_query = old_live_query

    capture.capture = capture_one
