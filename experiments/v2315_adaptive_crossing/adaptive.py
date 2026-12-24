"""Select a shorter causal commitment without shortening its complete brake."""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/v2310_crossing_persistent_axis"))
from axis import PersistentGate
from policy import BASE, GEOMETRY, KERNEL, PRODUCTION, SCORER, SPEED, TIMES, envelope, load, motion_tracker, pose_values, predict, union_belief

PULSES = (100, 50, 25, 5)
HOLD = 25
STOP = 2200
HORIZON = len(TIMES) - 1
DRIVE_WALL_S = 420
MAX_ROW_BYTES = 8192


def digest(array):
    data = np.ascontiguousarray(array, dtype="<f8")
    shape = repr(data.shape).encode()
    return hashlib.sha256(shape + b"\0" + data.tobytes()).hexdigest()


class AdaptiveGate(PersistentGate):
    def bundle(self):
        if self.estimate is None:
            return None
        cells = self.estimate["outer_state_cells"]
        lo, hi = envelope(union_belief, self.estimate, True)
        return {"tracked_at_s": self.estimate["time"], "track_age_s": self.estimate["age_s"],
                "outer_cells_sha256": digest(cells), "lo": lo, "hi": hi}

    def try_pulse(self, origin, native, forecast):
        assert native in (0, *PULSES)
        if forecast is None:
            return {"native": native, "admitted": False, "reason": "NO_CAUSAL_TRACK"}, None

        def allocator(setup):
            return BASE.Metadata.make(PRODUCTION.Adapter, setup)

        states, requests, legal = predict(KERNEL, allocator, self.setup, origin, native)
        poses = states[:, :3]
        static = pose_values(self.footprint, poses)
        dynamic = GEOMETRY.dynamic_lower(
            motion_tracker, self.footprint, poses, forecast["lo"], forecast["hi"])
        net = float(np.minimum(static, dynamic).min()) - .002
        receipt = {
            "native": native, "admitted": bool(legal and net >= KERNEL.REQUIRED),
            "minimum_raw_m": net, "static_minimum_raw_m": float(static.min()) - .002,
            "dynamic_minimum_raw_m": float(dynamic.min()) - .002,
            "required_raw_m": KERNEL.REQUIRED, "legal": legal,
            "prediction_states_sha256": digest(states),
            "prediction_actuator_sha256": digest(requests),
        }
        return receipt, states


def choose(gate, origin, forecast, size, require_initial_hold=False):
    hold = hold_states = None
    if require_initial_hold:
        hold, hold_states = gate.try_pulse(origin, 0, forecast)
        if not hold["admitted"]:
            return "REFUSE", 0, [], hold, None
    attempts = []
    for native in PULSES:
        if native > size:
            continue
        check, states = gate.try_pulse(origin, native, forecast)
        attempts.append(check)
        if check["admitted"]:
            return "FORWARD", native, attempts, hold, states
    if hold is None:
        hold, hold_states = gate.try_pulse(origin, 0, forecast)
    if hold["admitted"]:
        return "HOLD", min(HOLD, size), attempts, hold, hold_states
    return "TERMINAL_STOP", 0, attempts, hold, None


def execute(vehicle, gate, output, task, origin_from_vehicle, write):
    coverage_end = None
    last_track_error = None
    termination = "NORMAL_HORIZON"
    limit = time.monotonic() + DRIVE_WALL_S

    def scan():
        nonlocal last_track_error
        packet = vehicle.scan()
        if last_track_error is None:
            try:
                gate.observe(packet)
            except (AssertionError, ValueError, RuntimeError) as error:
                last_track_error = f"{type(error).__name__}: {error}"
        return packet

    with (output / "CAUSAL_DECISIONS.jsonl").open("x", buffering=1) as journal:
        while vehicle.count < task["normal_native_cap"]:
            index = vehicle.count
            body = vehicle.body()
            if np.linalg.norm(np.asarray(body[:2]) - task["goal_xy"]) <= .20 and abs(
                np.arctan2(np.sin(body[2]-task["goal_yaw"]), np.cos(body[2]-task["goal_yaw"]))
            ) <= .15:
                termination = "POSE_STOP_TRIGGER"
                break
            if time.monotonic() >= limit:
                termination = "BOUNDED_WALL_STOP"
                break
            packet = scan()
            origin = origin_from_vehicle(vehicle)
            remaining = task["normal_native_cap"] - index
            assert remaining % 5 == 0 and remaining >= 5
            budget = forecast = None
            error = last_track_error
            if error is None:
                try:
                    forecast = gate.bundle()
                    if forecast is not None:
                        budget = {key: forecast[key] for key in ("outer_cells_sha256", "tracked_at_s", "track_age_s")}
                    selected, size, attempts, hold, _ = choose(gate, origin, forecast, remaining, coverage_end is None)
                except (AssertionError, ValueError, RuntimeError) as exc:
                    error = f"{type(exc).__name__}: {exc}"
            if error is not None:
                selected, size, attempts, hold = ("REFUSE" if coverage_end is None else "TERMINAL_STOP"), 0, [], None
            if size:
                assert selected in ("FORWARD", "HOLD") and size % 5 == 0
                coverage_end = index + HORIZON
            row = {"native_tick": index, "time": packet["time"], "origin": origin,
                   "forecast": budget, "attempts": attempts, "hold": hold, "selected": selected,
                   "applied_native": size, "certified_until_native": coverage_end,
                   "qualification_error": error}
            encoded = json.dumps(row, allow_nan=False)
            assert len(encoded.encode()) + 1 <= MAX_ROW_BYTES
            journal.write(encoded + "\n")
            if selected == "REFUSE":
                raise RuntimeError("INITIAL_CAUSAL_HOLD_NOT_ADMITTED")
            if not size:
                termination = "NO_FRESH_CERTIFICATE"
                break
            assert coverage_end >= index + size + STOP
            for offset in range(size):
                if offset and offset % 5 == 0:
                    scan()
                vehicle.step(SPEED if selected == "FORWARD" else 0., 0., False)
            if index//500 != vehicle.count//500:
                write(output / "PROGRESS.json", {"native": vehicle.count,
                      "goal_distance_m": float(np.linalg.norm(np.asarray(vehicle.body()[:2])-task["goal_xy"]))})

    prefix = vehicle.count
    assert coverage_end is not None and coverage_end >= prefix+STOP
    begin = 5 if vehicle.sensor_rows and vehicle.sensor_rows[-1]["native_tick"] == prefix else 0
    for offset in range(STOP):
        if offset >= begin and offset % 5 == 0:
            vehicle.scan()
        vehicle.step(0., 0., False)
    return prefix, termination
