"""Run or qualify the existing fixed-duration policy on the held-out case."""
import gzip
import importlib.util
import json
import os
from pathlib import Path
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2435_b_heldout_fixed_ablation"
PARENT = RUNS / "v2407_joint_crossing_pairs"
REFERENCE = RUNS / "v2406_joint_crossing_references"
SCREEN = RUNS / "v2434_b_factorial_certificate/drive/RESULT.json"
CASE = "minus30"
KEY = "visible_crossing_B"
ARM = "DENSE-FIXED"
ARMS = (ARM,)
STOP = 2200
PULSE = 2100


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixed = load("phase_v2435_fixed_policy", EXP / "v2399_fixed_duration_ablation/run.py")
standard = fixed.dense.original
ref, online, entry = standard.ref, standard.online, standard.entry
original_execute = standard.execute
standard.OUT, standard.PARENT, standard.HERE, standard.ARMS = OUT, REFERENCE, HERE, ARMS
scoped = standard.scoped
Gate = fixed.Gate
read, write = ref.read, online.branch.write


def execute(vehicle, gate, output, task, arm):
    assert arm == ARM
    gate.task = task
    return original_execute(vehicle, gate, output, task, "LONG")


def drive_of(arm):
    return PARENT / CASE / KEY / arm / "drive"


def rehearsal(base):
    standard.preflight(CASE)
    root = drive_of("LONG") / "vehicle"
    setup = read(root / "SETUP.json")
    commands = read(root / "BODY_COMMANDS.json")
    task = read(entry.OUT / "CANDIDATE_TASKS.json")["tasks"][KEY]
    screen = next(row for row in read(SCREEN)["cases"] if row["case"] == CASE)
    trigger, pulse = screen["first_admitted"]["dense_fixed"]
    assert pulse == PULSE
    witness = next(row for row in screen["rows"] if row["native_tick"] == trigger)
    selected = next(action for action in witness["actions"] if action["pulse_native"] == pulse)
    fixture = load("phase_v2435_saved_vehicle", EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load("phase_v2435_exact_adapter", EXP / "v2385_shifted_certificates_attribution/screen.py")
    evidence = entry.OUT / "FIXED_REHEARSAL"
    evidence.mkdir()
    with gzip.open(root / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)

    class FirstDifferentCommand(Exception):
        pass

    class Vehicle(fixture.SavedVehicle):
        def step(self, speed, yaw_rate, reverse):
            index = self.count
            if [speed, yaw_rate, reverse] != [commands[index][1], commands[index][2], commands[index][5]]:
                raise FirstDifferentCommand(index)
            super().step(speed, yaw_rate, reverse)
            assert np.array_equal(self.adapter.last, self.trace["ctrl"][index, self.actuator_ids])

    with base.locks(), np.load(root / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        root / "INITIAL_STATE.npz", allow_pickle=False
    ) as initial:
        values = {name: trace[name] for name in ("qpos", "qvel", "ctrl")}
        vehicle = Vehicle(values, initial["state"], scans, commands, setup)
        vehicle.adapter = exact.exact_adapter(ref, setup)
        try:
            execute(vehicle, Gate(setup), evidence, task, ARM)
        except FirstDifferentCommand as error:
            assert error.args[0] == trigger
        else:
            raise RuntimeError("The fixed-duration policy did not diverge from the broad trace")

    proof = read(evidence / "LONG_CERTIFICATE.json")
    assert proof["admitted"] and proof["native_tick"] == trigger and proof["pulse_native"] == pulse
    assert proof["stop_native"] == STOP and proof["actor_m"] == selected["dense"]["actor_lower_m"]
    for key in ("rollout_state_sha256", "rollout_ctrl_sha256", "static_m", "floor_m"):
        assert proof[key] == selected["broad"][key], key
    write(entry.OUT / "FIXED_REHEARSAL_RESULT.json",
          {"passed": True, "exact_prior_commands": trigger, "certificate": proof, "new_physical_steps": 0})


def compare(base):
    equality = load("phase_v2435_trace_equality", EXP / "v2372_b_allocator_exact_audit/audit.py")
    broad, timed = drive_of("LONG"), drive_of("DENSE")
    actual = entry.OUT / KEY / ARM / "drive"
    for drive in (broad, timed, actual):
        assert all(read(drive / f"{name}.json")["passed"] for name in (
            "TRAJECTORY_AUDIT", "REPLAY", "INDEPENDENT_AUDIT"))
    arrived_cert = read(timed / "LONG_CERTIFICATE.json")
    fixed_cert = read(actual / "LONG_CERTIFICATE.json")
    assert fixed_cert == read(entry.OUT / "FIXED_REHEARSAL_RESULT.json")["certificate"]
    trigger = fixed_cert["native_tick"]
    assert arrived_cert["native_tick"] == trigger
    assert arrived_cert["pulse_native"] > fixed_cert["pulse_native"] == PULSE
    with base.locks():
        forecast = equality.compare_traces(broad, actual, read, trigger)
        duration = equality.compare_traces(actual, timed, read, trigger+PULSE)
    write(OUT / "PAIR/drive/RESULT.json", {
        "passed": True, "forecast_contrast": forecast, "duration_contrast": duration,
        "broad_fixed": read(broad / "RESULT.json"), "dense_fixed": read(actual / "RESULT.json"),
        "dense_goal_aware": read(timed / "RESULT.json"), "new_formal_tasks": 0,
    })


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    case, stage = sys.argv[1:]
    assert case == CASE
    scoped(case)
    base = load("phase_v2435_lock_context", EXP / "v2323_global_static_pair/dispatch.py")
    for key, digest in read(entry.OUT / "SOURCE_READBACK.json")["files"].items():
        assert online.branch.sha(ROOT / key) == digest, key
    online.branch.PULSE = PULSE
    online.branch.certificate = fixed.certificate
    if stage == "preflight":
        rehearsal(base)
    elif stage == "compare":
        compare(base)
    else:
        assert stage == ARM
        assert read(entry.OUT / "FIXED_REHEARSAL_RESULT.json")["passed"]
        standard.Gate = Gate
        standard.execute = execute
        standard.main()


if __name__ == "__main__":
    main()
