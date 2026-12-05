"""Only renew progress after recovering both safety certificates while stopped."""
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/v2315_adaptive_crossing"))
from adaptive import AdaptiveGate, DRIVE_WALL_S, HORIZON, HOLD, MAX_ROW_BYTES, SPEED, STOP, choose

SETTLED_WINDOW = 50


def settled(velocity):
    qvel = np.asarray(velocity, dtype=float)
    return bool(len(qvel) == SETTLED_WINDOW and np.linalg.norm(qvel[:, :2], axis=1).max() <= .03
                and abs(qvel[:, 5]).max() <= .03)


def execute(vehicle, gate, output, task, origin_from_vehicle, write):
    coverage_end = reserve_origin = recovery_start = None
    last_track_error = None
    termination = "NORMAL_HORIZON"
    limit = time.monotonic() + DRIVE_WALL_S

    def scan():
        nonlocal last_track_error
        packet = vehicle.scan()
        if last_track_error is None:
            try:
                gate.observe(packet)
            except (AssertionError, ValueError, RuntimeError) as exc:
                last_track_error = f"{type(exc).__name__}: {exc}"
        return packet

    with (output / "CAUSAL_DECISIONS.jsonl").open("x", buffering=1) as journal:
        while True:
            native = vehicle.count
            remaining = task["normal_native_cap"] - native
            in_recovery = recovery_start is not None
            if in_recovery and native == recovery_start + STOP:
                termination = "RESERVED_STOP_EXHAUSTED"
                break
            if remaining == 0 or time.monotonic() >= limit:
                termination = "NORMAL_HORIZON" if remaining == 0 else "BOUNDED_WALL_STOP"
                break
            body = vehicle.body()
            if not in_recovery and np.linalg.norm(np.asarray(body[:2])-task["goal_xy"]) <= .20 and abs(
                np.arctan2(np.sin(body[2]-task["goal_yaw"]), np.cos(body[2]-task["goal_yaw"]))
            ) <= .15:
                termination = "POSE_STOP_TRIGGER"
                break
            assert remaining >= 5 and remaining % 5 == 0
            packet = scan()
            origin = origin_from_vehicle(vehicle)
            recovery_before = recovery_start
            parked = in_recovery and native-recovery_start >= SETTLED_WINDOW and settled(
                [row["qvel"] for row in vehicle.rows[-SETTLED_WINDOW:]])
            forecast = None
            header = None
            error = last_track_error
            attempts = []
            hold = None
            proposal = None
            proposed = 0
            if error is None and (not in_recovery or parked):
                try:
                    forecast = gate.bundle()
                    if forecast is not None:
                        header = {key: forecast[key] for key in (
                            "outer_cells_sha256", "tracked_at_s", "track_age_s")}
                    proposal, proposed, attempts, hold, _ = choose(
                        gate, origin, forecast, remaining, coverage_end is None or in_recovery)
                except (AssertionError, ValueError, RuntimeError) as exc:
                    error = f"{type(exc).__name__}: {exc}"
            if error is not None:
                proposal, proposed, attempts, hold = None, 0, [], None
            if proposal == "FORWARD" or (not in_recovery and proposal == "HOLD"):
                selected, size = proposal, proposed
                coverage_end = native + HORIZON
                reserve_origin = native
                recovery_start = None
                assert coverage_end >= native+size+STOP
            elif coverage_end is None:
                selected, size = "REFUSE", 0
            else:
                if not in_recovery:
                    recovery_start = native
                    assert coverage_end >= recovery_start+STOP
                selected = "RESERVED_BRAKE"
                size = min(HOLD, remaining, recovery_start + STOP - native)
                assert size > 0 and native+size <= coverage_end
            row = {
                "native_tick": native, "time": packet["time"], "origin": origin,
                "forecast": header, "attempts": attempts, "hold": hold, "proposal": proposal,
                "proposed_native": proposed, "selected": selected, "applied_native": size,
                "certified_until_native": coverage_end, "certificate_origin_native": reserve_origin,
                "recovery_origin_before": recovery_before, "recovery_origin_after": recovery_start,
                "measured_settled": bool(parked), "qualification_error": error,
            }
            line = json.dumps(row, allow_nan=False)
            assert len(line.encode())+1 <= MAX_ROW_BYTES
            journal.write(line + "\n")
            if selected == "REFUSE":
                raise RuntimeError("INITIAL_CAUSAL_HOLD_NOT_ADMITTED")
            for offset in range(size):
                if offset and offset % 5 == 0:
                    scan()
                vehicle.step(SPEED if selected == "FORWARD" else 0., 0., False)
            if native//500 != vehicle.count//500:
                write(output / "PROGRESS.json", {"native": vehicle.count, "recovery_started_at": recovery_start,
                      "goal_distance_m": float(np.linalg.norm(np.asarray(vehicle.body()[:2])-task["goal_xy"]))})

    prefix = vehicle.count if recovery_start is None else recovery_start
    assert coverage_end is not None and coverage_end >= prefix+STOP >= vehicle.count
    while vehicle.count < prefix+STOP:
        if vehicle.count % 5 == 0 and (
            not vehicle.sensor_rows or vehicle.sensor_rows[-1]["native_tick"] != vehicle.count
        ):
            vehicle.scan()
        vehicle.step(0., 0., False)
    return prefix, termination
