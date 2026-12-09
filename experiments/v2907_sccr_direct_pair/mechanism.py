"""Read the original qualification candidates against unchanged motion and brake gates."""

import math
from zipfile import ZipFile

import numpy as np

from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2855_confirmation_offline_runtime_adapters.budget import (
    DecisionBudget, PREDICTION_FLOOR_M, STOP_TICKS,
)
from experiments.v2884_confirmation_g3_episode_contract.drive import identity
from experiments.v2887_confirmation_g3_candidate_selection.select_candidate import profile_requests
from experiments.v2907_sccr_direct_pair.sensor_archive import read_frame


CADENCE = 5
WHEELBASE_M = .6
FORECAST_TICKS = 4300


def entry_geometry(path, cursor, body):
    """Measure the turn from the current rear axle into the common reference."""
    x, y, yaw = body[:3]
    rear = np.asarray([x - .3 * math.cos(yaw), y - .3 * math.sin(yaw)])
    first = min(cursor, len(path) - 2)
    reference = np.asarray(path)
    heading_error = math.remainder(reference[first, 2] - yaw, math.tau)
    if np.linalg.norm(reference[first, :2] - rear) <= 1e-9 and first + 2 < len(path):
        first += 1
    approach = reference[first, :2] - rear
    segment = reference[first + 1, :2] - reference[first, :2]
    lengths = [np.linalg.norm(delta) for delta in (approach, segment, approach + segment)]
    turn = steer = None
    if min(lengths) > 1e-9:
        cross = float(approach[0] * segment[1] - approach[1] * segment[0])
        turn = math.atan2(cross, float(approach @ segment))
        steer = math.atan(WHEELBASE_M * 2. * cross / math.prod(lengths))
    return {"rear_cursor": cursor, "reference_heading_error_rad": heading_error,
            "entry_turn_rad": turn, "entry_center_steer_rad": steer}


def segment_minimum(clearance, moving):
    values = np.asarray(clearance)
    if (type(moving) is not int or moving <= 0 or values.shape != (moving + STOP_TICKS + 1,)
            or not np.isfinite(values).all()):
        raise ValueError("Mechanism evidence requires the original motion and the full brake")
    # Include the shared boundary in both slices.
    return {"motion_m": float(values[:moving + 1].min()), "brake_m": float(values[moving:].min())}


def causal_clearance(policy, field, padding, poses, bounds):
    low, high = (np.asarray(side)[:len(poses)] for side in bounds)
    if low.shape != (len(poses), 2) or high.shape != low.shape or np.any(low > high):
        raise ValueError("Forecast boxes do not match the original candidate tape")
    return policy.motion_tracker.paired_rectangle_clearance(field, poses, (low + high) / 2,
                                                           (high - low) / 2) - padding


def compare_certificates(static, actor, axis, moving, eligible):
    report = {"static": segment_minimum(static, moving), "periodic_history": None, "axis_only": None,
              "full_admitted": bool(eligible and np.min(static) >= PREDICTION_FLOOR_M),
              "axis_admitted": None, "first_actor_threshold_difference_offset": None,
              "first_actor_threshold_difference_segment": None}
    if actor is None:
        if axis is not None:
            raise ValueError("Axis-only sweep requires an actor forecast")
        return report
    report["periodic_history"] = segment_minimum(actor, moving)
    report["full_admitted"] &= bool(np.min(actor) >= PREDICTION_FLOOR_M)
    if axis is not None:
        report["axis_only"] = segment_minimum(axis, moving)
        report["axis_admitted"] = bool(eligible and np.min(static) >= PREDICTION_FLOOR_M
                                       and np.min(axis) >= PREDICTION_FLOOR_M)
        changes = np.flatnonzero((actor >= PREDICTION_FLOOR_M) != (axis >= PREDICTION_FLOOR_M))
        if len(changes):
            first = int(changes[0])
            report["first_actor_threshold_difference_offset"] = first
            report["first_actor_threshold_difference_segment"] = "motion" if first <= moving else "brake"
    return report


def verify_candidate(frozen, runner, fixed, policy, public, root, commands, row, full, axis, budget):
    motion = row["motion_ticks"]
    complete = np.vstack((commands[:motion], np.zeros((STOP_TICKS, 2))))
    if len(complete) != motion + STOP_TICKS:
        raise ValueError("Original proposal lacks requested motion samples")
    budget.remaining()
    original, poses = frozen.entry.certify(runner, fixed, policy, public, root, complete)
    field = policy.Gate(public).footprint
    static = policy.pose_values(field, poses) - runner.committed.shared.GEOMETRY_PADDING
    actor = axial = None
    proof = original
    if full is not None:
        proof = frozen.dynamic_proof(runner, policy, public, original, poses, full)
        padding = runner.committed.shared.PADDING
        actor = causal_clearance(policy, field, padding, poses, full)
        if axis is not None:
            axial = causal_clearance(policy, field, padding, poses, axis)
    if proof != row["proof"]:
        raise ValueError("Mechanism reconstruction differs from the recorded physical command certificate")
    invariants = original["legal"] and original["gear_sign_valid"] and original["stopped"]
    readout = compare_certificates(static, actor, axial, motion, invariants)
    if (bool(proof["admitted"]) != readout["full_admitted"]
            or min(readout["static"].values()) != proof["static_lower_m"]
            or (actor is not None and min(readout["periodic_history"].values()) != proof["actor_lower_m"])):
        raise ValueError("Segment bounds do not reconcile with the complete certificate")
    budget.remaining()
    return {"motion_ticks": motion, "brake_ticks": STOP_TICKS, "limits_except_clearance_passed": bool(invariants),
            "root_sha256": identity(root), "command_tape_sha256": runner.committed.digest(complete),
            "predicted_poses_sha256": proof["poses_sha256"], "predicted_controls_sha256": proof["controls_sha256"],
            "minimum_clearance_floor_m": PREDICTION_FLOOR_M, **readout}


def group_events(events):
    by_tick = {}
    kinds = {"measured_root", "native_proposal", "sccr_proposal", "decision", "standalone", "motion", "wait"}
    for row in events:
        kind = row["kind"]
        if kind not in kinds and not (kind == "worker_result" and row["mode"] == "candidate"):
            continue
        tick = row["origin"]["native_tick"] if kind == "measured_root" else row["tick"]
        slot = by_tick.setdefault(tick, {})
        if kind in slot:
            raise ValueError("Duplicate mechanism event at a measured origin")
        slot[kind] = row
    return by_tick


def decision_readout(drive, events, scans, method, name, setup):
    """Run after timing capture, under the arm's CPU2 locks and wall deadline."""
    from experiments.v2893_confirmation_g3_solver_output_binding import worker as frozen

    runner, _, fixed, policy = frozen.entry.contracts()
    public = runner.worker.public_setup(setup)
    task = inputs.read(drive / "PUBLIC_TASK.json")
    grouped = group_events(events)
    departure = next((row["tick"] for row in events if row["kind"] == "motion"), None)
    clocks = {row["origin_native"]: row for row in inputs.read(drive / "TIMING.json")["decision_timing"]}
    results = []
    with ZipFile(drive / "SHARED_SENSORS.zip") as tape, np.load(drive / "vehicle/NATIVE_TRACE.npz",
                                                             allow_pickle=False) as trace:
        velocities = trace["qvel"][:, :2]
        for tick, decision in sorted(grouped.items()):
            if tick not in clocks or "measured_root" not in decision or (method == "SCCR-CP" and departure is not None
                                                                        and tick > departure):
                continue
            root = {**decision["measured_root"]["origin"], "velocity": velocities[tick - 1].tolist()}
            bound, raw_frame = read_frame(tape, tick)
            if bound["frame"]["scan"] != scans[tick // CADENCE] or root["body"] != bound["frame"]["body"]:
                raise ValueError("Mechanism snapshot differs from the recorded causal frame")
            history = scans[:tick // CADENCE + 1]
            normalized = {key: value for key, value in root.items() if key not in ("sent_at", "body_measured_at")}
            proposal_kind = "native_proposal" if method == "RP-CCR" else "sccr_proposal"
            proposed = decision.get(proposal_kind)
            candidate = decision["worker_result"]["result"] if "worker_result" in decision else None
            reason = clocks[tick]["outcome"] if candidate is None else candidate["reason"]
            cursor = decision.get("decision", {}).get("route_cursor")
            caps = {"decision_seconds": 60, "measured_clearance_m": .15,
                    "predicted_clearance_m": PREDICTION_FLOOR_M, "stop_ticks": STOP_TICKS}
            result = {"native_tick": tick, "method": method, "measured_plant_sha256": identity(normalized),
                      "causal_history_sha256": inputs.digest(inputs.encode(history)),
                      "raw_frame_sha256": [inputs.digest(part) for part in raw_frame], "caps": caps,
                      "route_entry": entry_geometry(task["path"], cursor, root["body"]) if cursor is not None else None,
                      "reason": reason, "certificates": []}
            if proposed is None or candidate is None:
                result["candidate_rejection"] = "no_proposal_before_decision_ended"
                results.append(result)
                continue
            if candidate["origin_sha256"] != identity(root) or candidate["decision_tick"] != tick:
                raise ValueError("Candidate receipt belongs to another measured root")
            if method == "RP-CCR":
                proposal = proposed["result"]["proposal"]
                if proposed["result"]["origin_sha256"] != candidate["origin_sha256"]:
                    raise ValueError("Native search reply belongs to another measured root")
                commands = profile_requests(proposal)
                result["raw_proposal"] = {"code": proposal["code"], "actions": proposal["actions"]}
                first = commands[0].tolist() if len(commands) else None
            else:
                proposal = proposed["proposal"]
                first = proposal["request"][:2]
                commands = np.tile(first, (CADENCE, 1))
                result["raw_proposal"] = {"virtual": proposal["virtual"], "projection": proposal["projection"],
                                          "phase21_risk": proposal["risk"], "shield_reason": proposal["shield_reason"],
                                          "control_memory_before_applied_commit": proposal["controller_memory"],
                                          "body_waypoint": proposed["sccr_body_waypoint"]}
            result["candidate_rejection"] = candidate["rejection"]
            result["first_body_command"] = first
            result["first_projected_steer_rad"] = (
                math.atan(WHEELBASE_M * first[1] / first[0]) if first is not None and first[0] else None)

            budget = DecisionBudget()
            full_mode = axis_mode = None
            full = axis = None
            if setup["dynamic"] and candidate["certificates"]:
                full_mode, full = frozen.forecast(runner, policy, public, history, FORECAST_TICKS, axis_only=False)
                if full_mode != candidate["forecast"]:
                    raise ValueError("Mechanism snapshot no longer reproduces the full forecast mode")
                if method == "RP-CCR":
                    axis_mode, axis = frozen.forecast(runner, policy, public, history, FORECAST_TICKS, axis_only=True)
            result["full_forecast_mode"], result["axis_forecast_mode"] = full_mode, axis_mode
            result["certificates"] = [verify_candidate(frozen, runner, fixed, policy, public, root, commands,
                                                       row, full, axis, budget)
                                      for row in candidate["certificates"]]
            results.append(result)
    return {"assignment_id": name, "independent_process": True, "decisions": results,
            "new_vehicle_steps": 0, "new_actor_forwards": 0, "new_native_proposals": 0}
