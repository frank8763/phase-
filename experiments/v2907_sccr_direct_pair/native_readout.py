"""Read measured vehicle response and safety from native logs."""

import math

import numpy as np

from experiments.v2855_confirmation_offline_runtime_adapters.budget import ACTUAL_FLOOR_M, STOP_TICKS
from experiments.v2907_sccr_direct_pair.metrics import VALID_OUTCOMES, body_response


DT = .01
OBSTACLE_CONTACTS = {"robot_obstacle_contact", "robot_obstacle_penetration"}
ADVERSE_CONTACTS = OBSTACLE_CONTACTS | {"unknown_contact", "robot_self_contact"}


def read_native(trace, commands, contacts, terminal, *, causal_audit=None,
                failed_native_tick=None, failed_clearance_m=None):
    """Keep observed contact and clearance events even if a run is interrupted.

    Native trace row zero follows the first physical step. Contact row zero
    records reset. The applied command index is the tick before the step.
    """
    time = np.asarray(trace["time"], dtype=float)
    velocity = np.asarray(trace["qvel"], dtype=float)
    clearance = np.asarray(trace["clearance"], dtype=float)
    count = len(commands)
    if (time.shape != (count,) or clearance.shape != (count,) or velocity.ndim != 2
            or velocity.shape[0] != count or velocity.shape[1] < 2
            or not np.isfinite(velocity[:, :2]).all() or not np.isfinite(clearance).all()
            or not np.allclose(time, DT * np.arange(1, count + 1), rtol=0., atol=1e-8)):
        raise ValueError("Native trace does not match the applied command clock")
    if failed_native_tick is not None and (type(failed_native_tick) is not int or failed_native_tick != count + 1):
        raise ValueError("Failed native state must immediately follow recorded steps")
    if failed_clearance_m is not None:
        if (failed_native_tick is None or type(failed_clearance_m) not in (int, float)
                or not math.isfinite(failed_clearance_m)):
            raise ValueError("Failed-step clearance lacks its actual native tick")
        clearance = np.append(clearance, failed_clearance_m)
    exposure = count if failed_native_tick is None else failed_native_tick
    if len(contacts) > exposure + 1:
        raise ValueError("Recorded contacts exceed measured physical exposure")

    first_applied = None
    previous = 0.
    for tick, row in enumerate(commands):
        if (type(row) is not list or len(row) != 6 or type(row[5]) is not bool
                or any(type(value) not in (int, float) or not math.isfinite(value) for value in row[:5])
                or row[0] < previous):
            raise ValueError("Malformed applied command row")
        if first_applied is None and row[1:3] != [0., 0.] and row[5] is False:
            first_applied = tick
        previous = row[0]

    obstacle_contacts = adverse_contacts = 0
    for frame in contacts:
        for row in frame:
            if (not isinstance(row, (list, tuple)) or len(row) != 4 or type(row[2]) is not str
                    or type(row[3]) not in (int, float) or not math.isfinite(row[3])):
                raise ValueError("Malformed recorded contact")
            obstacle_contacts += row[2] in OBSTACLE_CONTACTS
            adverse_contacts += row[2] in ADVERSE_CONTACTS

    speed = np.linalg.norm(velocity[:, :2], axis=1)
    body = None
    if first_applied is not None and first_applied >= STOP_TICKS:
        samples = ({"native_tick": index + 1, "translational_speed_m_s": float(speed[index])}
                   for index in range(first_applied, count))
        body = body_response(first_applied, samples)

    classification = terminal["classification"]
    complete = classification in VALID_OUTCOMES
    below_floor = int(np.count_nonzero(clearance < ACTUAL_FLOOR_M))
    retained_stop = None
    if complete:
        if (terminal["independent_audit_complete"] is not True or not causal_audit
                or causal_audit["passed"] is not True or causal_audit["independent_process"] is not True
                or causal_audit["native_ticks"] != count or terminal["vehicle_steps"] != count
                or causal_audit["complete_stop_ticks"] != STOP_TICKS or count < 2 * STOP_TICKS
                or exposure != count or len(contacts) != count + 1):
            raise ValueError("Complete native evidence requires the independent full-stop audit")
        if (any(row[5] for row in commands)
                or any(row[1:3] != [0., 0.] for row in commands[:STOP_TICKS] + commands[-STOP_TICKS:])
                or speed[-1] > .03 or below_floor or adverse_contacts):
            raise ValueError("Stopped outcome contradicts measured command or safety evidence")
        retained_stop = True
    elif classification not in ("technical_censor", "unexecuted") or (classification == "unexecuted" and exposure):
        raise ValueError("Invalid native record for the terminal disposition")

    return {
        "exposure_native_steps": exposure,
        "clearance_observed_native_steps": len(clearance),
        "contact_observed_native_steps": max(0, len(contacts) - 1),
        "minimum_observed_native_clearance_m": float(clearance.min()) if len(clearance) else None,
        "native_steps_below_measured_floor": below_floor,
        "obstacle_contact_events_including_reset": obstacle_contacts,
        "adverse_contact_events_including_reset": adverse_contacts,
        "observed_safety_event": True if below_floor or adverse_contacts else (False if complete else None),
        "retained_stop_verified": retained_stop,
        "first_applied_native_tick": first_applied,
        "vehicle_response": body,
        "first_command_to_strict_stop_sim_seconds": (
            (count - first_applied) * DT if classification == "strict_arrival" and first_applied is not None else None
        ),
    }
