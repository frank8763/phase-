"""Reuse the prospective dynamic pipeline for a fixed-duration ablation."""
import fcntl
import gzip
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
ORIGINAL = ROOT / "runs/v2390_dense_causal_prospective"
OUT = ROOT / "runs/v2399_fixed_duration_ablation"
PULSE = 2100
STOP = 2200
CASE = "minus30"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dense = load("phase_v2399_dense", EXP / "v2390_dense_causal_prospective/run.py")
dense.OUT, dense.HERE, dense.PULSES = OUT, HERE, (PULSE,)
ref, entry, online = dense.ref, dense.entry, dense.online
modules, KEY, Gate = dense.modules, dense.KEY, dense.Gate
ARMS, scoped, execute = dense.ARMS, dense.scoped, dense.execute
goal_aware_certificate = dense.certificate


def certificate(gate, origin, clock):
    proof, states, lower, upper = goal_aware_certificate(gate, origin, clock)
    assert proof["pulse_native"] == PULSE and proof["stop_native"] == STOP
    proof["admitted"] = bool(proof["dense_available"] and proof["legal_and_settled"] and
                             min(proof["actor_m"], proof["static_m"]) >= proof["floor_m"])
    trial, = proof["lengths_considered"]
    trial["admitted"] = proof["admitted"]
    return proof, states, lower, upper


def qualify(case):
    assert case == CASE
    saved = dense.BASELINE / case / KEY / "SHORT/drive/vehicle"
    setup = ref.read(saved / "SETUP.json")
    with gzip.open(saved / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    task = ref.read(entry.OUT / "CANDIDATE_TASKS.json")["tasks"][KEY]
    source = ref.read(ROOT / "runs/v2389_shifted_dense_observation/drive/RESULT.json")
    selected = next(row for row in source["cases"] if row["case"] == case)
    expected = next(row for row in selected["attempts"] if row["pulse_native"] == PULSE
                    and row["dense_causal_forecast"]["causal_action_admitted"])
    assert expected["dense_causal_forecast"]["offline_actor_coverage_excess_m"] <= 1e-7
    template = load("phase_v2399_saved_vehicle", EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load("phase_v2399_exact_actuator", EXP / "v2385_shifted_certificates_attribution/screen.py")
    commands = ref.read(saved / "BODY_COMMANDS.json")
    scope = entry.OUT / "REHEARSAL"
    scope.mkdir(exist_ok=False)

    class FirstChangedCommand(Exception):
        pass

    class Vehicle(template.SavedVehicle):
        def step(self, speed, yaw_rate, reverse):
            tick = self.count
            if [speed, yaw_rate, reverse] != [commands[tick][1], commands[tick][2], commands[tick][5]]:
                raise FirstChangedCommand(tick)
            super().step(speed, yaw_rate, reverse)
            assert np.array_equal(self.adapter.last, self.trace["ctrl"][tick, self.actuator_ids])

    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant, np.load(saved / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        saved / "INITIAL_STATE.npz", allow_pickle=False
    ) as initial:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        vehicle = Vehicle({name: trace[name] for name in ("qpos", "qvel", "ctrl")},
                          initial["state"], scans, commands, setup)
        vehicle.adapter = exact.exact_adapter(ref, setup)
        try:
            execute(vehicle, Gate(setup), scope, task, "DENSE")
        except FirstChangedCommand as error:
            trigger = error.args[0]
        else:
            raise RuntimeError("Fixed duration produced no certified departure on the saved record")

    result = ref.read(scope / "LONG_CERTIFICATE.json")
    assert result["native_tick"] == trigger == expected["native_tick"]
    assert result["pulse_native"] == PULSE and result["stop_native"] == STOP
    for key in ("rollout_state_sha256", "rollout_ctrl_sha256"):
        assert result[key] == expected["certificate"][key], key
    assert abs(result["actor_m"] - expected["dense_causal_forecast"]["causal_actor_lower_m"]) <= 1e-12
    assert abs(result["predicted_goal_distance_m"] - expected["predicted_goal_distance_m"]) <= 1e-12
    online.branch.write(entry.OUT / "REHEARSAL_RESULT.json", {
        "passed": True, "first_changed_request_native": trigger, "selected_certificate": result,
        "verified_exact_prior_commands": trigger, "new_physical_steps": 0,
    })


def compare():
    scopes = {
        "broad_fixed": dense.BASELINE / CASE / KEY / "LONG/drive",
        "dense_fixed": OUT / CASE / KEY / "DENSE/drive",
        "dense_goal_aware": ORIGINAL / CASE / KEY / "DENSE/drive",
    }
    for scope in scopes.values():
        for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"):
            assert ref.read(scope / f"{name}.json")["passed"]
    fixed = ref.read(scopes["dense_fixed"] / "LONG_CERTIFICATE.json")
    selected = ref.read(scopes["dense_goal_aware"] / "LONG_CERTIFICATE.json")
    assert fixed["native_tick"] == selected["native_tick"]
    assert fixed["pulse_native"] == PULSE < selected["pulse_native"]
    other = ref.read(ORIGINAL / "plus30" / KEY / "DENSE/drive/LONG_CERTIFICATE.json")
    other_trials, = [trial for trial in other["lengths_considered"] if trial["pulse_native"] == PULSE]
    assert other_trials["admitted"] and other["pulse_native"] == PULSE
    equality = load("phase_v2399_exact_pair", EXP / "v2372_b_allocator_exact_audit/audit.py")
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        broad_prefix = equality.compare_traces(scopes["broad_fixed"], scopes["dense_fixed"],
                                              ref.read, fixed["native_tick"])
        duration_prefix = equality.compare_traces(scopes["dense_fixed"], scopes["dense_goal_aware"],
                                                 ref.read, fixed["native_tick"] + PULSE)
    online.branch.write(entry.OUT / "PAIR/drive/RESULT.json", {
        "passed": True, "broad_fixed_pair": broad_prefix, "duration_pair": duration_prefix,
        "arms": {name: ref.read(scope / "RESULT.json") for name, scope in scopes.items()},
        "fixed_certificate": fixed, "goal_aware_certificate": selected,
        "other_shift_already_selected_fixed_duration": other["pulse_native"], "new_formal_tasks": 0,
    })


dense.certificate, dense.qualify = certificate, qualify


if __name__ == "__main__":
    case, stage = sys.argv[1:]
    assert case == CASE
    if stage == "compare":
        assert dense.os.sched_getaffinity(0) == {2}
        dense.scoped(case)
        admission = ref.read(entry.OUT / "ADMISSION_READBACK.json")
        assert all(online.branch.sha(ROOT / name) == sha for name, sha in admission["files"].items())
        compare()
    else:
        dense.main()
