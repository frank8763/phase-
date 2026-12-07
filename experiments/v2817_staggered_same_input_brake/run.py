"""Evaluate two matched brake certificates without a plant simulation."""
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
SCOPE = RUNS / HERE.name
FIXTURES = RUNS / "v2816_staggered_refusal_pair_inputs/INPUT_READINESS.json"
SOURCE = RUNS / "v2813_staggered_common_delay_references"
LAYOUT = "north_staggered_opening_negative_offset"
PUBLIC_KEYS = ("known", "actuator_ids", "limits", "slew_per_second", "dt")
PACKET_KEYS = ("native_tick", "time", "xy", "yaw", "ranges")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def reference_modules():
    folder = EXP / "v2813_staggered_common_delay_references"
    sys.modules["dispatch"] = load(folder / "dispatch.py", "phase_registered_v2813")
    reference = load(folder / "run.py", "phase_saved_v2813_reference")
    reference.bind(f"{LAYOUT}_positive_axis_limit")
    return reference, reference.modules()


def read(path):
    return json.loads(path.read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def paired_forecast(axis, history, ages, periodic):
    clock = axis["tracked_at_s"]
    recent = [sample for sample in history if sample[0] >= clock - 40.]
    interval = periodic.bounds(recent, clock + ages) if len(recent) >= 3 else None
    if interval is None:
        return None
    lo, hi = axis["lo"].copy(), axis["hi"].copy()
    lo[:, :, 0] = np.maximum(lo[:, :, 0], interval[0][:, None])
    hi[:, :, 0] = np.minimum(hi[:, :, 0], interval[1][:, None])
    valid = np.all(lo <= hi, axis=2)
    if not np.all(valid.any(axis=1)):
        return None
    # Duplicating a surviving cell keeps the union and its array shape.
    seconds, cells = np.nonzero(~valid)
    surviving = valid.argmax(axis=1)[seconds]
    lo[seconds, cells], hi[seconds, cells] = lo[seconds, surviving], hi[seconds, surviving]
    return {**axis, "lo": lo, "hi": hi}


def check(phase, fixture, reference, modules, saved, exact, periodic):
    _, dense, fixed, geometry = modules
    drive = SOURCE / f"{LAYOUT}_{phase}_axis_limit" / "drive"
    vehicle_path = drive / "vehicle"
    for name, sha256 in fixture["files"].items():
        assert sha((ROOT / name).read_bytes()) == sha256, name
    tick = fixture["native_tick"]
    setup = read(vehicle_path / "SETUP.json")
    public = {key: setup[key] for key in PUBLIC_KEYS}
    with gzip.open(vehicle_path / "SENSORS.json.gz", "rt") as stream:
        packets = [{key: packet[key] for key in PACKET_KEYS} for packet in json.load(stream)[:tick // 5 + 1]]
    assert packets[-1]["native_tick"] == tick and len(packets) == fixture["causal_packets"]
    prefix = json.dumps(packets, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    assert sha(prefix) == fixture["causal_prefix_sha256"]
    commands = read(vehicle_path / "BODY_COMMANDS.json")
    with np.load(vehicle_path / "NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
        vehicle_path / "INITIAL_STATE.npz", allow_pickle=False,
    ) as initial:
        trace = {key: data[key] for key in ("qpos", "qvel", "ctrl")}
        vehicle = saved.SavedVehicle(trace, initial["state"], packets, commands, public)
    vehicle.adapter = exact.exact_adapter(dense.ref, public)
    for command in commands[:tick]:
        vehicle.step(command[1], command[2], command[5])
    assert vehicle.count == tick
    clock = packets[-1]["time"]
    measured_root = fixed.live_origin(vehicle, clock)
    gate = dense.ref.GATES["RP-CCR-AXIS"](public)
    history = []
    for packet in packets:
        gate.observe(packet)
        state = gate.axis_gate.estimate
        if state is not None and packet["native_tick"] % 50 == 0:
            cells = np.asarray(state["outer_state_cells"])
            history.append((packet["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))

    steer = reference.reference.steer
    ages = np.arange(steer.FORECAST + 1) * public["dt"]
    axis = gate.bundle()
    assert axis is not None and axis["tracked_at_s"] == clock
    production = fixed.ProductionGate(public)
    result, captured, root, poses, _ = steer.evaluate(production, measured_root, fixture["request"], gate, geometry, axis)
    sealed = json.loads((drive / "REFERENCE_CERTIFICATES.jsonl").read_bytes().splitlines()[-2])
    assert sealed["tick"] == tick and sealed["proof"] == result
    assert not result["admitted"] and result["stop_native"] == fixture["stop_native"] == 2200

    intersection = paired_forecast(axis, history, ages, periodic)
    changed = None
    if intersection is not None:
        changed, changed_trace, _, changed_poses, _ = steer.evaluate(
            production, measured_root, fixture["request"], gate, geometry, intersection)
        assert np.array_equal(captured, changed_trace) and np.array_equal(poses, changed_poses)
        assert all(changed[key] == result[key] for key in ("legal", "static_motion_m", "static_stop_m", "trace_sha256"))

    predictor = fixed.prediction.Predictor(production.setup, root, fixed.rpccr_pose.PARAMETERS)
    predictor.adapter = exact.exact_adapter(SimpleNamespace(PRODUCTION=fixed.production), public)
    predictor.adapter.last = np.asarray(root["last_ctrl"]).copy()
    predictor.adapter.integral = root["integral"]
    speed, yaw = fixture["request"]
    independent = np.asarray([np.concatenate(predictor.step(speed if i < 5 else 0., yaw if i < 5 else 0.))
                              for i in range(len(captured))])
    profile_error = float(np.abs(independent - captured).max())
    assert profile_error <= 1e-8

    # The archived actor state is used only after both candidate proofs.
    truth = exact.actor_at(setup["actor"], clock + ages[:len(poses)])
    with np.load(vehicle_path / "NATIVE_TRACE.npz", allow_pickle=False) as data:
        measured_actor = data["mocap_pos"][tick - 1:, setup["actor"]["mocap_id"], :2]
    assert len(measured_actor) == 2201
    assert np.abs(truth[:len(measured_actor)] - measured_actor).max() <= 1e-7
    coverage = {}
    for name, outer in (("axis_cells", axis), ("periodic_intersection", intersection)):
        if outer is None:
            coverage[name] = None
            continue
        lo, hi = (outer[key][:len(poses)] for key in ("lo", "hi"))
        coverage[name] = max(0., float(np.maximum(lo-truth[:, None], truth[:, None]-hi).max(axis=2).min(axis=1).max()))
    assert coverage["axis_cells"] <= 1e-7
    return {"native_tick": tick, "axis_cells": result, "periodic_intersection": changed,
            "independent_profile_error": profile_error, "actor_coverage_gap_m": coverage,
            "production_predictions": 1 + int(changed is not None), "independent_predictions": 1,
            "periodic_coverage_passed": changed is not None and coverage["periodic_intersection"] <= 1e-7}


def main():
    assert sys.argv[1:] == ["refusal-pair", "capture"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py", "phase_v2817_prediction_boundary")
    with base.locks():
        for name, expected in read(SCOPE / "SOURCE_READBACK.json")["files"].items():
            assert sha((ROOT / name).read_bytes()) == expected, name
        reference, modules = reference_modules()
        saved = load(EXP / "v2352_online_entry_trace_validation/screen.py", "phase_v2817_saved_trace")
        exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py", "phase_v2817_exact_model")
        periodic = load(EXP / "v2361_crossing_periodic_constraint_tube/tube.py", "phase_v2817_periodic")
        fixtures = read(FIXTURES)["fixtures"]
        assert {name: row["native_tick"] for name, row in fixtures.items()} == {"positive": 8320, "negative": 8290}
        rows = {phase: check(phase, fixtures[phase], reference, modules, saved, exact, periodic)
                for phase in ("positive", "negative")}
        result = SCOPE / "drive/RESULT.json"
        result.parent.mkdir(exist_ok=False)
        base.record.save(result, base.record.transport.encoded({
            "roots": rows, "diagnostic_only": True, "new_vehicle_steps": 0, "new_replay_steps": 0,
            "new_native_proposals": 0, "new_formal_assignments": 0, "new_navigation_assignments": 0,
        }))


if __name__ == "__main__":
    main()
