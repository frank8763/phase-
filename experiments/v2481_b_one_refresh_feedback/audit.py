"""Regenerate public hold and causal control from recorded physical measurements."""
import gzip
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

import run


def rows(path):
    if path.is_file():
        return [json.loads(line) for line in path.read_text().splitlines()]
    return []


def audit(scope, output):
    run.scoped(scope.parents[2].name)
    method = scope.parent.name
    assert method in run.ARMS
    art = output / "AUDIT_RECONSTRUCTION"
    art.mkdir(exist_ok=False)
    helper = run.load("phase_v2382_saved_vehicle", run.ROOT / "experiments/v2352_online_entry_trace_validation/screen.py")
    read = run.ref.read
    source = scope / "vehicle"
    setup = read(source / "SETUP.json")
    actor = setup["actor"]
    task = read(run.entry.OUT / "CANDIDATE_TASKS.json")["tasks"][run.KEY]
    commands = read(source / "BODY_COMMANDS.json")
    counts = read(scope / "CAPABILITY_SUMMARY.json")
    with gzip.open(source / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    with np.load(source / "NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
        source / "INITIAL_STATE.npz", allow_pickle=False
    ) as initial:
        trace = {name: data[name] for name in data.files}
        state = initial["state"]

    class ExactVehicle(helper.SavedVehicle):
        def __init__(self):
            super().__init__(trace, state, scans, commands, setup)
            ids = setup["actuator_ids"]
            limits = np.zeros((max(ids)+1, 2))
            limits[ids] = setup["limits"]
            names = ("left_front_steer_act", "right_front_steer_act", "left_rear_wheel_act", "right_rear_wheel_act")
            actuators = dict(zip(names, ids, strict=True))
            model = SimpleNamespace(actuator_ctrlrange=limits, actuator_ctrllimited=np.ones(len(limits), dtype=bool))
            api = SimpleNamespace(mjtObj=SimpleNamespace(mjOBJ_ACTUATOR=0), mj_name2id=lambda _, __, name: actuators[name])
            self.adapter = run.ref.PRODUCTION.Adapter(model, api, setup["dt"])
            assert np.array_equal(self.adapter.commands.rate/.08, setup["slew_per_second"])

        def step(self, speed, yaw_rate, reverse):
            tick = self.count
            super().step(speed, yaw_rate, reverse)
            assert np.array_equal(self.adapter.last, trace["ctrl"][tick, self.actuator_ids]), tick

    vehicle = ExactVehicle()
    plans = {}
    coverage = []

    def actor_at(time):
        phase = actor["omega_rad_s"]*time + actor["phase_rad"]
        return np.asarray(actor["anchor_xy"]) + (actor["amplitude_m"]*np.sin(phase))[:, None]*np.asarray(actor["axis_xy"])

    assert np.max(abs(actor_at(trace["time"])-trace["mocap_pos"][:, 0, :2])) <= 1e-7

    def record_plan(kind, pulse, states, lower, lo, hi):
        tick = vehicle.count
        truth = actor_at(scans[tick//5]["time"]+np.arange(len(states))*.01)
        outside = np.min(np.max(np.maximum(lo-truth[:, None, :], truth[:, None, :]-hi), axis=2), axis=1)
        coverage.append(max(0., float(outside.max())))
        plans[kind, tick, pulse] = (states, lower)

    class TrackingGate(run.Gate):
        def try_pulse(self, origin, pulse, forecast):
            verdict, states = super().try_pulse(origin, pulse, forecast)
            if verdict["admitted"]:
                kind = "public" if forecast.get("public_strip", False) else "measured"
                record_plan(kind, pulse, states, verdict["minimum_raw_m"], forecast["lo"], forecast["hi"])
            return verdict, states


    normal, termination = run.execute(vehicle, TrackingGate(setup), art, task, method, register=record_plan)
    assert vehicle.count == len(commands) == counts["actual_native"] == normal+run.STOP
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[normal:])
    for name in ("BOOTSTRAP.jsonl", "CAUSAL_DECISIONS.jsonl", "LONG_ATTEMPTS.jsonl", "LONG_CERTIFICATE.json",
                 "NATIVE_DECISIONS.jsonl", "FEEDBACK_SPANS.jsonl"):
        real, reproduced = scope / name, art / name
        assert real.exists() == reproduced.exists(), name
        if real.is_file():
            assert real.read_bytes() == reproduced.read_bytes(), name
    assert float(trace["clearance"].min()) >= .15-1e-8 and float(trace["self_margin"].min()) >= -1e-10
    assert counts["bad_contacts"] == 0 and counts["stop_native"] == run.STOP
    q = trace["qpos"]
    yaw = np.arctan2(2*(q[:, 3]*q[:, 6]+q[:, 4]*q[:, 5]), 1-2*(q[:, 5]**2+q[:, 6]**2))
    error, margin = [], []

    def reserve(begin, end, key):
        if begin == end:
            return
        _, tick, _ = key
        states, lower = plans[key]
        expected = states[begin-tick+1:end-tick+1, :3]
        assert len(expected) == end-begin
        angle = yaw[begin:end]-expected[:, 2]
        deviation = np.linalg.norm(q[begin:end, :2]-expected[:, :2], axis=1) + math.hypot(.44, .375)*abs(np.arctan2(np.sin(angle), np.cos(angle)))
        error.append(float(deviation.max()))
        margin.append(lower-.15-error[-1])

    bootstrap = rows(scope / "BOOTSTRAP.jsonl")
    driving = rows(scope / "CAUSAL_DECISIONS.jsonl")
    short_start = driving[0]["native_tick"] if driving else None
    public = [row["native_tick"] for row in bootstrap if row["kind"] == "PUBLIC_HOLD" and row["certificate"]["admitted"]]
    end_bootstrap = short_start if short_start is not None else vehicle.count
    for index, start in enumerate(public):
        end = public[index+1] if index+1 < len(public) else end_bootstrap
        reserve(start, end, ("public", start, 0))
    plan = None
    end = end_bootstrap
    for decision in driving:
        tick = decision["native_tick"]
        assert end == tick
        action, size = decision["selected"], decision["applied_native"]
        if action != "RESERVED_BRAKE":
            plan = ("measured", tick, size if action == "FORWARD" else 0)
        end = tick+size
        reserve(tick, end, plan)
    cert_path = scope / "LONG_CERTIFICATE.json"
    trigger = None
    if cert_path.is_file():
        cert = read(cert_path)
        trigger = cert["native_tick"]
        assert end == trigger
        for span in rows(scope / "FEEDBACK_SPANS.jsonl"):
            assert span["start"] == end
            key = ("feedback", span["origin"], span["pulse"]) if span["kind"] == "feedback" else plan
            reserve(span["start"], span["end"], key)
            end = span["end"]
        assert end == vehicle.count
    elif end < vehicle.count:
        reserve(end, vehicle.count, plan)
    reference = run.ROOT / "runs/v2407_joint_crossing_pairs/minus30/visible_crossing_B/DENSE/drive/vehicle"
    prefix = run.ref.read(run.entry.OUT / "EXPECTED_CAUSAL_ROOT.json")["native_tick"]
    assert trigger == prefix
    with np.load(source / "INITIAL_STATE.npz", allow_pickle=False) as current, np.load(
        reference / "INITIAL_STATE.npz", allow_pickle=False
    ) as original:
        assert current.files == original.files
        assert all(np.array_equal(current[key], original[key]) for key in current.files)
    with np.load(reference / "NATIVE_TRACE.npz", allow_pickle=False) as archived:
        assert all(np.array_equal(trace[key][:prefix], archived[key][:prefix]) for key in archived.files)
    expected = read(reference / "BODY_COMMANDS.json")[:prefix]
    assert len(expected) == prefix
    assert all(left[1:] == right[1:] for left, right in zip(commands[:prefix], expected, strict=True))
    wall_clock_mismatches = sum(left[0] != right[0] for left, right in zip(commands[:prefix], expected, strict=True))
    for name, size in (("CONTACTS", prefix+1), ("SENSORS", prefix//5+1)):
        with gzip.open(source / f"{name}.json.gz", "rt") as a, gzip.open(
            reference / f"{name}.json.gz", "rt"
        ) as b:
            assert json.load(a)[:size] == json.load(b)[:size], name
    run.online.branch.write(output / "PAIR_ENTRY_AUDIT.json", {
        "passed": True, "same_initial_state_and_first_packet": True, "same_measured_prefix_native": prefix,
        "recorder_wall_clock_mismatch_rows": wall_clock_mismatches,
    })
    stopped = run.online.rules.settled(trace["qvel"][-run.online.rules.SETTLED_WINDOW:])
    return {"passed": bool(stopped and min(margin) >= 0 and max(coverage) <= 1e-7),
            "long_triggered": trigger is not None, "causal_long_trigger_native": trigger, "controlled_departure_native": short_start,
            "actual_full_stop_native": run.STOP, "reconstructed_controls": vehicle.count, "termination": termination,
            "maximum_forecast_excess_m": max(coverage), "minimum_realized_reserve_m": min(margin),
            "maximum_pose_error_m": max(error), "actor_truth_offline_only": True}


if __name__ == "__main__":
    scope = Path(sys.argv[1])
    result = audit(scope, scope)
    run.online.branch.write(scope / "TRAJECTORY_AUDIT.json", result)
    assert result["passed"]
