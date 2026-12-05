"""Independently reconstruct prospective decisions and certify their executed coverage."""
import gzip
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(scope):
    pair = load("phase_v2357_pair_entry", HERE / "run.py")
    if not (scope / "LONG_CERTIFICATE.json").exists():
        auditor = load("phase_v2357_baseline_audit", ROOT / "experiments/v2332_dynamic_alternate_phase/audit.py")
        auditor.original.AdaptiveGate = auditor.GATES["RP-CCR-AXIS"]
        report = {**auditor.original.audit(scope), "long_triggered": False}
    else:
        report = long_audit(scope, pair)
    pair.online.branch.write(scope / "TRAJECTORY_AUDIT.json", report)
    assert report["passed"]


def long_audit(scope, pair):
    helper = load("phase_v2357_saved_vehicle", ROOT / "experiments/v2352_online_entry_trace_validation/screen.py")
    read = pair.ref.read
    terminal = read(scope / "CAPABILITY_SUMMARY.json")
    setup = read(scope / "vehicle/SETUP.json")
    actor = setup["actor"]
    art = scope / "AUDIT_RECONSTRUCTION"
    art.mkdir(exist_ok=False)
    commands = read(scope / "vehicle/BODY_COMMANDS.json")
    with gzip.open(scope / "vehicle/SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as saved, np.load(
        scope / "vehicle/INITIAL_STATE.npz", allow_pickle=False,
    ) as initial:
        trace = {key: saved[key] for key in ("qpos", "qvel", "ctrl", "time", "clearance", "self_margin", "mocap_pos")}
        vehicle = helper.SavedVehicle(trace, initial["state"], packets, commands, setup)

    assert float(trace["clearance"].min()) >= .15-1e-8 and float(trace["self_margin"].min()) >= -1e-10

    def actor_at(times):
        phase = actor["omega_rad_s"]*times+actor["phase_rad"]
        return np.asarray(actor["anchor_xy"]) + (actor["amplitude_m"]*np.sin(phase))[:, None]*np.asarray(actor["axis_xy"])

    assert np.max(abs(actor_at(trace["time"])-trace["mocap_pos"][:, 0, :2])) <= 1e-7
    plans = {}

    def record_plan(pulse, states, lo, hi, lower):
        tick = vehicle.count
        truth = actor_at(packets[tick//5]["time"]+np.arange(len(states))*.01)
        excess = np.min(np.max(np.maximum(lo-truth[:, None, :], truth[:, None, :]-hi), axis=2), axis=1)
        plans[tick, pulse] = (states, lower, max(0., float(excess.max())))

    class TrackingGate(pair.PairedGate):
        def try_pulse(self, origin, pulse, forecast):
            outcome, states = super().try_pulse(origin, pulse, forecast)
            if outcome["admitted"]:
                record_plan(pulse, states, forecast["lo"], forecast["hi"], outcome["minimum_raw_m"])
            return outcome, states

    original_long = pair.online.branch.certificate

    def capture_long(gate, origin, timestamp):
        cert, states, lo, hi = original_long(gate, origin, timestamp)
        if cert["admitted"]:
            record_plan(cert["pulse_native"], states, lo, hi, min(cert["static_m"], cert["actor_m"]))
        return cert, states, lo, hi

    pair.online.branch.certificate = capture_long
    task = read(pair.OUT / "CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    try:
        normal, termination = pair.online.execute(vehicle, TrackingGate(setup), art, task)
    finally:
        pair.online.branch.certificate = original_long
    assert vehicle.count == terminal["actual_native"] == len(commands) == normal+2200
    assert termination == "CERTIFIED_LONG_REFUGE"
    for name in ("CAUSAL_DECISIONS.jsonl", "LONG_ATTEMPTS.jsonl", "LONG_CERTIFICATE.json"):
        assert (scope / name).read_bytes() == (art / name).read_bytes(), name
    cert = read(scope / "LONG_CERTIFICATE.json")
    decisions = [json.loads(line) for line in (scope / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()]
    decisions.append({"native_tick": cert["native_tick"], "selected": "LONG",
                      "applied_native": cert["pulse_native"]+cert["stop_native"]})
    margin, error, excess = math.inf, 0., 0.
    plan = None
    for decision in decisions:
        tick = decision["native_tick"]
        size = decision["applied_native"]
        kind = decision["selected"]
        if kind != "RESERVED_BRAKE":
            pulse = cert["pulse_native"] if kind == "LONG" else size if kind == "FORWARD" else 0
            states, lower, coverage = plans[tick, pulse]
            plan = tick, states, lower
            excess = max(excess, coverage)
        start, states, lower = plan
        expected = states[tick-start+1:tick-start+size+1, :3]
        actual = trace["qpos"][tick:tick+size]
        assert len(expected) == len(actual) == size
        yaw = np.arctan2(2*(actual[:, 3]*actual[:, 6]+actual[:, 4]*actual[:, 5]),
                         1-2*(actual[:, 5]**2+actual[:, 6]**2))
        angle = yaw-expected[:, 2]
        deviation = float(np.max(np.linalg.norm(actual[:, :2]-expected[:, :2], axis=1)
                                 + math.hypot(.44, .375)*abs(np.arctan2(np.sin(angle), np.cos(angle)))))
        margin, error = min(margin, lower-.15-deviation), max(error, deviation)
    stopped = bool(np.max(np.linalg.norm(trace["qvel"][-50:, :2], axis=1)) <= .03
                   and np.max(abs(trace["qvel"][-50:, 5])) <= .03)
    assert terminal["bad_contacts"] == 0 and terminal["stop_native"] == 2200
    return {"passed": stopped and excess <= 1e-7 and margin >= 0, "long_triggered": True,
            "trigger_native": cert["native_tick"], "predicted_actor_clearance_m": cert["actor_m"],
            "reconstructed_command_rows": len(commands), "actor_coverage_excess_m": excess,
            "maximum_pose_error_m": error, "minimum_realized_reserve_m": margin,
            "actual_stop_native": 2200, "new_formal_tasks": 0, "truth_offline_only": True}


if __name__ == "__main__":
    assert len(sys.argv) == 2
    main(Path(sys.argv[1]))
