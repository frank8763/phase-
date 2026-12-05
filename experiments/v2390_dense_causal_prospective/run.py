"""Execute the dense, goal-aware continuation without access to actor truth."""
import fcntl
import gzip
import importlib.util
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2390_dense_causal_prospective"
BASELINE = ROOT / "runs/v2382_shifted_crossing_pairs"
KEY = "visible_crossing_B"
CASES = ("minus30", "plus30")
ARMS = ("SHORT", "DENSE")
PULSES = (1600, 2100, 2600, 3100)
STOP = 2200


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


modules = ROOT / "experiments"
original = load("phase_v2390_original_controller", modules / "v2382_shifted_crossing_pairs/run.py")
refined = load("phase_v2390_dense_tube", modules / "v2361_crossing_periodic_constraint_tube/tube.py")
online, entry, ref, base = original.online, original.entry, original.ref, original.base
base_certificate = online.branch.certificate


def scoped(case):
    assert case in CASES
    entry.OUT, entry.REFERENCE = OUT / case, original.PARENT / case / KEY / "REFERENCE/drive"


class Gate(original.Gate):
    def __init__(self, setup):
        super().__init__(setup)
        self.history = []

    def observe(self, scan):
        repeated = scan["native_tick"] == self.last_tick
        super().observe(scan)
        if not repeated and self.estimate is not None and scan["native_tick"] % 50 == 0:
            cells = np.asarray(self.estimate["outer_state_cells"])
            self.history.append((scan["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))


def certificate(gate, origin, clock):
    tried = []
    remaining = gate.task["normal_native_cap"] - gate.last_tick
    selected = None
    for pulse in PULSES:
        if pulse > remaining:
            break
        online.branch.PULSE = pulse
        broad, states, lo, hi = base_certificate(gate, origin, clock)
        times = clock+.01*np.arange(len(states))
        past = [row for row in gate.history if row[0] >= clock-40.]
        interval = refined.bounds(past, times) if len(past) >= 3 else None
        proof = dict(broad)
        proof["broad_actor_m"] = broad["actor_m"]
        proof["broad_admitted"] = broad["admitted"]
        proof["dense_available"] = False
        if interval is not None:
            lower, upper = lo.min(axis=1), hi.max(axis=1)
            lower[:, 1] = np.maximum(lower[:, 1], interval[0])
            upper[:, 1] = np.minimum(upper[:, 1], interval[1])
            if np.all(lower <= upper):
                lo, hi = lower[:, None, :], upper[:, None, :]
                proof["dense_available"] = True
                geometry = online.branch.screen
                proof["actor_m"] = float(geometry.GEOMETRY.dynamic_lower(geometry.motion_tracker,
                    gate.footprint, states[:, :3], lo, hi).min()-.002)
                proof["lower_tube_sha256"], proof["upper_tube_sha256"] = geometry.digest(lo), geometry.digest(hi)
        distance = math.dist(states[-1, :2], gate.task["goal_xy"])
        heading = abs(math.remainder(float(states[-1, 2])-gate.task["goal_yaw"], math.tau))
        proof.update(predicted_goal_distance_m=distance, predicted_goal_heading_rad=heading, causal_history_frames=len(past),
                     admitted=bool(proof["dense_available"] and proof["legal_and_settled"] and distance <= .45 and heading <= .15
                       and min(proof["actor_m"], proof["static_m"]) >= proof["floor_m"]))
        tried.append(proof)
        selected = proof, states, lo, hi
        if proof["admitted"]:
            break
    assert selected is not None
    result, states, lo, hi = selected
    online.branch.PULSE = result["pulse_native"] if result["admitted"] else PULSES[0]
    return {**result, "lengths_considered": tried}, states, lo, hi


def execute(vehicle, gate, output, task, arm):
    assert arm == "DENSE"
    gate.task = task
    online.branch.PULSE = PULSES[0]
    return original.execute(vehicle, gate, output, task, "LONG")


def qualify(case):
    source = BASELINE / case / KEY / "SHORT/drive"
    saved = source / "vehicle"
    setup = ref.read(saved / "SETUP.json")
    with gzip.open(saved / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    measured_limit = ref.read(entry.OUT / "CANDIDATE_TASKS.json")["tasks"][KEY]
    expected = ref.read(ROOT / "runs/v2389_shifted_dense_observation/drive/RESULT.json")["cases"]
    expected = next(row for row in expected if row["case"] == case)
    admissible = [row for row in expected["attempts"] if row["predicted_pose_endpoint"]
                  and row["dense_causal_forecast"]["causal_action_admitted"]
                  and row["dense_causal_forecast"]["offline_actor_coverage_excess_m"] <= 1e-7]
    assert admissible
    witness = admissible[0]
    scope = entry.OUT / "REHEARSAL"
    scope.mkdir(exist_ok=False)
    template = load("phase_v2390_rehearsal_vehicle", modules / "v2352_online_entry_trace_validation/screen.py")
    exact = load("phase_v2390_actuator_memory", modules / "v2385_shifted_certificates_attribution/screen.py")
    commands = ref.read(saved / "BODY_COMMANDS.json")

    class Selected(Exception):
        pass

    class RehearsalVehicle(template.SavedVehicle):
        def step(self, speed, yaw_rate, reverse):
            index = self.count
            if [speed, yaw_rate, reverse] != [commands[index][1], commands[index][2], commands[index][5]]:
                assert (scope / "LONG_CERTIFICATE.json").is_file()
                raise Selected(index)
            super().step(speed, yaw_rate, reverse)
            assert np.array_equal(self.adapter.last, self.trace["ctrl"][index, self.actuator_ids])

    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant, np.load(saved / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        saved / "INITIAL_STATE.npz", allow_pickle=False
    ) as initial:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        vehicle = RehearsalVehicle({key: trace[key] for key in ("qpos", "qvel", "ctrl")}, initial["state"], scans, commands, setup)
        vehicle.adapter = exact.exact_adapter(ref, setup)
        try:
            execute(vehicle, Gate(setup), scope, measured_limit, "DENSE")
        except Selected as exc:
            first = exc.args[0]
        else:
            raise RuntimeError("No admitted deviation from the original physical short record")
    cert = ref.read(scope / "LONG_CERTIFICATE.json")
    assert cert["native_tick"] == first == witness["native_tick"]
    assert cert["pulse_native"] == witness["pulse_native"] and cert["stop_native"] == STOP
    assert cert["rollout_state_sha256"] == witness["certificate"]["rollout_state_sha256"]
    assert cert["rollout_ctrl_sha256"] == witness["certificate"]["rollout_ctrl_sha256"]
    assert abs(cert["actor_m"]-witness["dense_causal_forecast"]["causal_actor_lower_m"]) <= 1e-12
    online.branch.write(entry.OUT / "REHEARSAL_RESULT.json", {"passed": True, "first_changed_request_native": first,
        "selected_certificate": cert, "verified_exact_prior_commands": first, "new_physical_steps": 0})


def main():
    assert os.sched_getaffinity(0) == {2}
    case, stage = sys.argv[1:]
    scoped(case)
    source = ref.read(entry.OUT / "SOURCE_READBACK.json")
    assert all(online.branch.sha(ROOT / name) == digest for name, digest in source["files"].items())
    raw = ref.read(entry.OUT / "ARCHIVE_INPUTS.json")
    assert all(online.branch.sha(ROOT / name) == digest for name, digest in raw.items())
    online.branch.certificate = certificate
    if stage == "preflight":
        qualify(case)
        return
    admission = ref.read(entry.OUT / "ADMISSION_READBACK.json")
    assert all(online.branch.sha(ROOT / name) == digest for name, digest in admission["files"].items())
    if stage == "compare":
        load("phase_v2390_comparison", HERE / "compare.py").main(sys.modules[__name__], case)
        return
    assert stage == "DENSE"
    base.HERE, base.OUT = HERE, entry.OUT
    base.SCOPE = entry.OUT / KEY / stage / "drive"
    base.TASKS = entry.OUT / "CANDIDATE_TASKS.json"
    base.SCORER.CROSSINGS = original.PARENT / case
    base.Gate = Gate
    base.execute = lambda vehicle, gate, output, task: execute(vehicle, gate, output, task, stage)
    base.main()


if __name__ == "__main__":
    main()
