"""Run the long-commitment trigger prospectively from a clean initial state."""
import importlib.util
import json
from pathlib import Path
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2351_online_causal_refuge"
ALT = ROOT / "runs/v2332_dynamic_alternate_phase"
SCOPE = OUT / "visible_crossing_B/REFUGE-ONLINE/drive"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


original = load("phase_v2351_original_online", ROOT / "experiments/v2331_dynamic_axis_ablation/run_crossing.py")
branch = load("phase_v2351_full_stop_certificate", ROOT / "experiments/v2346_crossing_certified_refuge_branch/run.py")
rules = load("phase_v2351_short_recovery_rules", ROOT / "experiments/v2317_crossing_reacquire/recovery.py")
branch.PULSE = 2100
base = original.base


def emit(stream, row):
    data = json.dumps(row, allow_nan=False)
    assert len(data.encode())+1 <= rules.MAX_ROW_BYTES
    stream.write(data + "\n")


def execute(vehicle, gate, output, task):
    coverage_end = reserve_origin = recovery_start = None
    tried = set()
    tracking_error = None
    termination = "NORMAL_HORIZON"
    deadline = time.monotonic()+rules.DRIVE_WALL_S

    def scan():
        nonlocal tracking_error
        packet = vehicle.scan()
        if tracking_error is None:
            try:
                gate.observe(packet)
            except (AssertionError, ValueError, RuntimeError) as exc:
                tracking_error = f"{type(exc).__name__}: {exc}"
        return packet

    with (output / "CAUSAL_DECISIONS.jsonl").open("x", buffering=1) as short_log, (
        output / "LONG_ATTEMPTS.jsonl"
    ).open("x", buffering=1) as long_log:
        while True:
            native = vehicle.count
            remaining = task["normal_native_cap"]-native
            in_recovery = recovery_start is not None
            if in_recovery and native == recovery_start+rules.STOP:
                termination = "RESERVED_STOP_EXHAUSTED"
                break
            if remaining == 0 or time.monotonic() >= deadline:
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
            origin = base.current_origin(vehicle)
            recovery_before = recovery_start
            parked = in_recovery and native-recovery_start >= rules.SETTLED_WINDOW and rules.settled(
                [row["qvel"] for row in vehicle.rows[-rules.SETTLED_WINDOW:]])
            header = proposal = hold = None
            attempted = []
            proposed = 0
            error = tracking_error
            if error is None and (not in_recovery or parked):
                try:
                    forecast = gate.bundle()
                    if forecast is not None:
                        header = {key: forecast[key] for key in ("outer_cells_sha256", "tracked_at_s", "track_age_s")}
                    proposal, proposed, attempted, hold, _ = rules.choose(
                        gate, origin, forecast, remaining, coverage_end is None or in_recovery)
                except (AssertionError, ValueError, RuntimeError) as exc:
                    error = f"{type(exc).__name__}: {exc}"
            if error is not None:
                proposal, proposed, attempted, hold = None, 0, [], None

            if parked and recovery_start not in tried:
                tried.add(recovery_start)
                if proposal != "FORWARD" and error is None and header is not None and remaining >= branch.PULSE:
                    cert, _, _, _ = branch.certificate(gate, origin, packet["time"])
                    emit(long_log, {"native_tick": native, "recovery_origin": recovery_start, **cert})
                    if cert["admitted"]:
                        branch.write(output / "LONG_CERTIFICATE.json", {"native_tick": native,
                            "root_selected_by_causal_trigger": True, "recorded_before_action": True, **cert})
                        for offset in range(branch.PULSE+rules.STOP):
                            if offset and offset % 5 == 0:
                                vehicle.scan()
                            vehicle.step(rules.SPEED if offset < branch.PULSE else 0., 0., False)
                            if vehicle.count % 500 == 0:
                                base.PRIOR.drive.pilot.write(output / "PROGRESS.json", {"native": vehicle.count,
                                    "phase": "REFUGE_FORWARD" if offset < branch.PULSE else "FULL_BRAKE"})
                        return native+branch.PULSE, "CERTIFIED_LONG_REFUGE"

            if proposal == "FORWARD" or (not in_recovery and proposal == "HOLD"):
                selected, size = proposal, proposed
                coverage_end = native+rules.HORIZON
                reserve_origin = native
                recovery_start = None
                assert coverage_end >= native+size+rules.STOP
            elif coverage_end is None:
                selected, size = "REFUSE", 0
            else:
                if not in_recovery:
                    recovery_start = native
                    assert coverage_end >= recovery_start+rules.STOP
                selected, size = "RESERVED_BRAKE", min(rules.HOLD, remaining, recovery_start+rules.STOP-native)
                assert size > 0 and native+size <= coverage_end
            emit(short_log, {"native_tick": native, "time": packet["time"], "origin": origin,
                 "forecast": header, "attempts": attempted, "hold": hold, "proposal": proposal,
                 "proposed_native": proposed, "selected": selected, "applied_native": size,
                 "certified_until_native": coverage_end, "certificate_origin_native": reserve_origin,
                 "recovery_origin_before": recovery_before, "recovery_origin_after": recovery_start,
                 "measured_settled": bool(parked), "qualification_error": error})
            if selected == "REFUSE":
                raise RuntimeError("INITIAL_CAUSAL_HOLD_NOT_ADMITTED")
            for offset in range(size):
                if offset and offset % 5 == 0:
                    scan()
                vehicle.step(rules.SPEED if selected == "FORWARD" else 0., 0., False)
    prefix = vehicle.count if recovery_start is None else recovery_start
    assert coverage_end is not None and coverage_end >= prefix+rules.STOP >= vehicle.count
    while vehicle.count < prefix+rules.STOP:
        if vehicle.count % 5 == 0 and (not vehicle.sensor_rows or vehicle.sensor_rows[-1]["native_tick"] != vehicle.count):
            vehicle.scan()
        vehicle.step(0., 0., False)
    return prefix, termination


if __name__ == "__main__":
    base.HERE, base.OUT, base.SCOPE = HERE, OUT, SCOPE
    base.TASKS = ALT / "TASKS.json"
    base.SCORER.CROSSINGS = ALT
    base.Gate = original.GATES["RP-CCR-AXIS"]
    base.execute = execute
    base.main()
