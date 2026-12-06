"""Rebuild the saved shared roots and vary only the analytic request speed."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import EXP, LAYOUTS, OUT, ROOT, load


ROOT_TICK, STOP = 2200, 2200
SPEEDS = (.08, .10)
METHODS = ("rp-ccr", "rpp")


def lines(path):
    return [json.loads(row) for row in path.read_text().splitlines()]


def sensitivity(base, pair, capture, worker, environment, policy, scope, phase_name):
    phase = next(key for key in pair.ANCHORS if key.endswith(f"_{phase_name}_axis_limit"))
    anchor = pair.ANCHORS[phase]
    task = pair.public_task(pair.ZERO / phase / "TASK.json")
    setup = base.read(anchor / "vehicle/SETUP.json")
    public = {key: setup[key] for key in pair.reference.PUBLIC_KEYS}
    _, dense, fixed, _ = environment
    committed = worker.committed
    saved = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    trace, initial, packets, commands, _ = pair.tape(anchor)
    assert len(commands) == ROOT_TICK
    vehicle = saved.SavedVehicle(trace, initial, packets, commands, setup)
    vehicle.adapter = worker.exact.exact_adapter(dense.ref, setup)
    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    history = []
    for tick in range(ROOT_TICK + 1):
        if tick % 5 == 0:
            packet = vehicle.scan()
            actor.observe({key: packet[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")})
            estimate = actor.axis_gate.estimate
            if estimate is not None and tick % 50 == 0:
                cells = np.asarray(estimate["outer_state_cells"])
                history.append((packet["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
        if tick < ROOT_TICK:
            command = commands[tick]
            vehicle.step(command[1], command[2], command[5])
    assert packet == packets[-1] and vehicle.maximum_ctrl_error == 0. and pair.stopped(vehicle)
    stamp = packet["time"]
    root = fixed.live_origin(vehicle, stamp)
    origin = math.dist(vehicle.body()[:2], task["goal_xy"])
    ages = np.arange(capture.DURATIONS[0] + STOP + 1) * committed.shared.DT
    hulls = committed.shared.hull(actor, history, stamp, ages, worker.periodic, policy.union_belief)
    mode = next(key for key in ("periodic_history", "axis_cells", "public_strip") if hulls[key] is not None)
    bounds = hulls[mode]
    truth = worker.exact.actor_at(setup["actor"], stamp + ages)
    gap = float(max(0., np.maximum(bounds[0] - truth, truth - bounds[1]).max()))
    assert gap <= 1e-7
    field = policy.Gate(public).footprint
    gate = fixed.ProductionGate(public)
    hold, _ = committed.zero_proof(gate, policy, field, root, tuple(b[:STOP + 1] for b in bounds))
    assert hold["admitted"]
    decoder = pair.scoped(EXP / "v2671_vertical_equal_long_four_methods", "block_policy.py", "phase_v2752_frozen_profile_decoder")
    decoder.DURATIONS = capture.DURATIONS

    def predict(requests):
        n = len(requests) + 1
        proof, _, predicted = committed.sequence_proof(
            fixed, worker.exact, public, policy, field, root, (bounds[0][:n], bounds[1][:n]), requests)
        progress = origin - math.dist(predicted[-1, :2], task["goal_xy"])
        return {"proof": proof, "progress_m": progress, "passes_progress_and_complete_brake": proof["admitted"] and progress >= .005}

    methods = {}
    for method, original_speed in zip(METHODS, SPEEDS, strict=True):
        drive = scope / f"{phase_name}-{method}" / "drive"
        decisions = lines(drive / "DECISIONS.jsonl")
        assert decisions[0] == {"kind": "hold", "native": ROOT_TICK, "forecast": mode, "proof": hold}
        native = lines(drive / "NATIVE_REPLIES.jsonl")[0]
        assert native["native"] == ROOT_TICK and native["attempt"] == 0
        assert native["observation_sha256"] == capture.identity(packet)
        response = native["response"]
        if method == "rp-ccr":
            prefix = decoder.profile_prefix(response["profile"])
        else:
            assert response["status"] == 0 and response["command"][0] == original_speed
            speed, yaw = response["command"]
            prefix = np.broadcast_to([speed, float(np.clip(yaw, -speed / 1.32, speed / 1.32))],
                                     (capture.DURATIONS[0], 2))
        assert np.all(np.isfinite(prefix)) and np.all(prefix[:, 0] == original_speed)
        curvature = prefix[:, 1] / original_speed
        assert (np.abs(curvature) <= 1. / 1.32 + 1e-12).all()
        originals = {row["motion_native"]: row for row in decisions
                     if row["kind"] == "candidate" and row["native"] == ROOT_TICK}
        checked = {}
        for duration, expected in originals.items():
            requests = np.vstack((prefix[:duration], np.zeros((STOP, 2))))
            if method == "rp-ccr":
                assert committed.digest(requests) == expected["requests_sha256"]
            verified = predict(requests)
            assert verified["proof"] == expected["proof"] and verified["progress_m"] == expected["goal_progress_m"]
            checked[duration] = verified
        assert checked
        measurements = {}
        for speed in SPEEDS:
            altered = np.column_stack((np.full(len(prefix), speed), curvature * speed))
            measurements[str(speed)] = {
                str(duration): checked[duration] if speed == original_speed and duration in checked else
                predict(np.vstack(((prefix if speed == original_speed else altered)[:duration], np.zeros((STOP, 2)))))
                for duration in capture.DURATIONS if duration <= len(prefix)
            }
        methods[method] = {"original_speed_m_s": original_speed, "original_certificates_verified": len(checked),
                           "request_ticks_available": len(prefix), "rows_by_speed": measurements}
    return {"root_native": ROOT_TICK, "forecast_mode": mode, "actor_coverage_gap_m": gap, "methods": methods}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, digest in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        results = {}
        for key, (scope, _) in LAYOUTS.items():
            source = EXP / scope.name
            previous = sys.modules["dispatch"]
            try:
                sys.modules["dispatch"] = load(source / "dispatch.py", f"phase_v2752_{key}_inputs")
                pair = load(source / "run.py", f"phase_v2752_{key}_comparison")
            finally:
                sys.modules["dispatch"] = previous
            _, capture, worker, environment = pair.modules()
            import policy

            results[key] = {phase: sensitivity(base, pair, capture, worker, environment, policy, scope, phase)
                            for phase in ("positive", "negative")}
        drive = OUT / "drive"
        drive.mkdir()
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({
            "layouts": results, "new_physical_steps": 0, "new_proposal_calls": 0, "new_formal_assignments": 0,
        }))


if __name__ == "__main__":
    main()
