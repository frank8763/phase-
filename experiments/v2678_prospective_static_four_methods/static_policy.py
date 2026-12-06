"""Apply the shared long-block selection to each static native proposal."""
import hashlib
import json
import math
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, GRID, KEY, OUT, QUALIFICATION, ROOT, load


STOP = 2200
MOTION_CAP = 24000
DECISIONS = 24
DURATIONS = (3400, 2600, 2100, 1600, 800, 400, 160, 80, 5)


def scoped(folder, filename, name):
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(folder / "dispatch.py", name + "_inputs")
        return load(folder / filename, name)
    finally:
        sys.modules["dispatch"] = previous


def frozen_reference(filename, name):
    source = EXP / "v2637_staggered_signed_reference_physical"
    config = load(source / "dispatch.py", name + "_inputs")
    config.SCOPE = QUALIFICATION / KEY / "REFERENCE/drive"
    config.OUT = OUT
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = config
        return load(source / filename, name)
    finally:
        sys.modules["dispatch"] = previous


def live_query(driver, fixed, method, public, manifest, directory):
    candidate = scoped(EXP / "v2644_staggered_signed_native_entry", "run.py", "phase_v2678_frozen_solvers")
    candidate.GRID = GRID
    native = scoped(EXP / "v2469_dynamic_native_proposal_binding", "run.py", "phase_v2678_native_view")
    inputs = directory / "inputs"
    inputs.mkdir(parents=True)
    (inputs / "SETUP.json").write_text(json.dumps(public, sort_keys=True) + "\n")
    production = scoped(EXP / "v2669_vertical_rpccr_production_entry", "run.py", "phase_v2678_frozen_proposal")
    binary = production.library(production.PROPOSER) if method == "RP-CCR" else None
    if binary is not None:
        import rpccr_planner

        p = rpccr_planner.PARAMETERS
        params = np.asarray([p["gain_a"], p["steering_rate_b"], *p["steering_discrete"], *p["speed_discrete"],
                             *p["lateral_discrete"], p["curvature_speed_coefficient"]])
        limits, rates = np.asarray(public["limits"]), np.asarray(public["slew_per_second"])

    def query(vehicle, packet, task):
        view = native.ControllerView(vehicle, packet, inputs)
        try:
            if method == "RPP":
                return candidate.rpp(driver, view, task, manifest, directory)
            if method == "DWA":
                return candidate.dwa(driver, view, task, manifest, True)
            if method == "MPPI":
                return candidate.mppi(driver, view, task, manifest, directory)
            origin = fixed.live_origin(vehicle, packet["time"])
            initial = fixed.rpccr_pose.initial(origin)
            initial["state"][4] = origin["lateral_m_s"]
            memory = np.r_[initial["last_ctrl"], initial["integral"]]
            state = np.ascontiguousarray(initial["state"], dtype=np.float64)
            profile = production.propose(binary, public, task, origin, state, memory, limits, rates, params)
            return {"profile": profile}
        except (AssertionError, RuntimeError, OSError, ValueError) as error:
            return {"technical_error": f"{type(error).__name__}: {error}"}

    return query


def observation_hash(packet):
    observation = {key: packet[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")}
    return hashlib.sha256(json.dumps(observation, sort_keys=True, allow_nan=False).encode()).hexdigest()


def execute(runner, capture, vehicle, setup, modules, journal, method, query, authority=None):
    import policy

    worker, fixed = runner.worker, modules[2]
    committed = worker.committed
    public = worker.public_setup(setup)
    field = policy.Gate(public).footprint
    task = runner.read(QUALIFICATION / KEY / "TASK.json")
    signed = np.asarray(task["signed_path"])
    assert np.all(signed[:, 3] == 1.)
    path = signed[:, :3]
    brake = np.zeros((STOP, 2))
    moved, cursor = 0, 0
    retained = None
    status, reason = "other_nonarrival", "decision_budget"
    committed.reference.scan(vehicle)

    def check(origin, requests):
        initial = fixed.rpccr_pose.initial(origin)
        initial["state"][4] = origin["lateral_m_s"]
        predictor = committed.control.predictor(fixed, worker.exact, public, initial)
        proof, poses = runner.certify(predictor, requests, 1, field, policy, public)
        return proof, (origin["native_tick"], poses, proof), poses

    def sequence(_fixed, _exact, _public, _policy, _field, root, _bounds, requests):
        return check(root, requests)

    static = SimpleNamespace(committed=SimpleNamespace(sequence_proof=sequence, digest=committed.digest), exact=worker.exact)
    unused_bounds = np.zeros((DURATIONS[0] + STOP + 1, 2))

    def move(requests, certificate):
        if authority is not None:
            authority(vehicle.count, vehicle.count + len(requests), certificate)
        committed.advance(vehicle, requests)

    with journal.open("x", buffering=1) as stream:
        for decision in range(DECISIONS):
            start = vehicle.count
            packet = vehicle.sensor_rows[-1]
            origin = fixed.live_origin(vehicle, packet["time"])
            try:
                hold, fallback, poses = check(origin, brake)
            except (AssertionError, RuntimeError, ValueError) as error:
                capture.write(stream, {"kind": "proof_error", "native": start, "error": f"{type(error).__name__}: {error}"})
                status, reason = "technical_censor", "standalone_brake_proof_error"
                break
            capture.write(stream, {"kind": "hold", "native": start, "proof": hold})
            if not hold["admitted"]:
                status, reason = "safety_refusal", "standalone_brake_refused"
                break
            retained = fallback
            if capture.pose_reached(poses[-1], task):
                reason = "predicted_goal_brake"
                break
            if moved >= MOTION_CAP:
                reason = "motion_budget"
                break
            if decision:
                x, y, yaw, *_ = vehicle.body()
                rear = [x - .3 * math.cos(yaw), y - .3 * math.sin(yaw)]
                cursor += int(np.argmin(np.linalg.norm(path[cursor:, :2] - rear, axis=1)))
                cursor = min(cursor, len(path) - 2)
            leg = path[cursor:].tolist()
            proposal_task = {**task, "path": leg, "leg": leg, "cursor": cursor}
            selected, rejected, cause = capture.select(query, method, vehicle, proposal_task, packet, origin,
                                                        (unused_bounds, unused_bounds), static, fixed, policy,
                                                        field, public, MOTION_CAP - moved, stream)
            if selected is None:
                status, reason = rejected, cause
                break
            evidence, retained, moves = selected
            capture.write(stream, {"kind": "motion", "native": start, "route_index": cursor, **evidence})
            move(moves, retained)
            moved += len(moves)
            if evidence["predicted_goal"]:
                reason = "predicted_goal_after_motion"
                break
        assert retained is not None and retained[0] + len(retained[1]) - 1 == vehicle.count + STOP
        move(brake, retained)
        outcome = {"classification": status, "termination": reason, "motion_native": moved,
                   "executed_gears": [{"gear": 1, "motion_native": moved, "stop_native": STOP}],
                   "stop_native": STOP, "physical_steps": vehicle.count}
        capture.write(stream, {"kind": "terminal", **outcome})
    return outcome


def capture_policy():
    source = EXP / "v2671_vertical_equal_long_four_methods"
    policy_source = scoped(source, "block_policy.py", "phase_v2678_equal_long_policy")
    return policy_source.capture_policy()
