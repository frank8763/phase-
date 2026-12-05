"""Verify actuator memory, exact causal reconstruction and both physical prefixes."""
import fcntl
import gzip
import importlib.util
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2372_b_allocator_exact_audit"
ORIGINAL = ROOT / "runs/v2368_b_prospective_pair"
KEY = "visible_crossing_B"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_long(scope, pair):
    frozen = load("phase_v2372_causal_audit", ROOT / "experiments/v2357_crossing_a_paired_commitment/audit.py")
    saved = load("phase_v2372_saved_vehicle", ROOT / "experiments/v2352_online_entry_trace_validation/screen.py")

    class ExactSavedVehicle(saved.SavedVehicle):
        def __init__(self, trace, state, packets, commands, setup):
            super().__init__(trace, state, packets, commands, setup)
            ids = setup["actuator_ids"]
            limits = np.zeros((max(ids)+1, 2))
            limits[ids] = setup["limits"]
            model = SimpleNamespace(actuator_ctrlrange=limits, actuator_ctrllimited=np.ones(len(limits), dtype=bool))
            names = ("left_front_steer_act", "right_front_steer_act", "left_rear_wheel_act", "right_rear_wheel_act")
            mapping = dict(zip(names, ids, strict=True))
            api = SimpleNamespace(mjtObj=SimpleNamespace(mjOBJ_ACTUATOR=0), mj_name2id=lambda _, __, name: mapping[name])
            actuator = pair.ref.PRODUCTION.Adapter(model, api, setup["dt"])
            assert np.array_equal(actuator.commands.rate/.08, setup["slew_per_second"])
            self.adapter = actuator

        def step(self, speed, yaw_rate, reverse):
            index = self.count
            super().step(speed, yaw_rate, reverse)
            assert np.array_equal(self.adapter.last, self.trace["ctrl"][index, self.actuator_ids]), index

    original_load = frozen.load

    def use_exact_vehicle(name, path):
        name_expected = "phase_v2357_saved_vehicle"
        if name == name_expected:
            return SimpleNamespace(SavedVehicle=ExactSavedVehicle)
        return original_load(name, path)

    frozen.load = use_exact_vehicle
    return {**frozen.long_audit(scope, pair), "exact_native_allocator_memory_and_controls": True}


def compare_traces(short, long, read, trigger):
    vehicle = [path / "vehicle" for path in (short, long)]
    setup = [read(path / "SETUP.json") for path in vehicle]
    assert setup[0] == setup[1]
    with np.load(vehicle[0] / "INITIAL_STATE.npz", allow_pickle=False) as left, np.load(
        vehicle[1] / "INITIAL_STATE.npz", allow_pickle=False
    ) as right:
        assert left.files == right.files and all(np.array_equal(left[field], right[field]) for field in left.files)
    first, second = [read(path / "BODY_COMMANDS.json") for path in vehicle]
    shared = min(len(first), len(second))
    change = next((i for i in range(shared) if first[i][1:] != second[i][1:]), None)
    assert change == trigger and (change is not None or len(first) == len(second))
    prefix = change if change is not None else shared
    assert prefix > 0
    with np.load(vehicle[0] / "NATIVE_TRACE.npz", allow_pickle=False) as left, np.load(
        vehicle[1] / "NATIVE_TRACE.npz", allow_pickle=False
    ) as right:
        assert left.files == right.files
        assert all(np.array_equal(left[field][:prefix], right[field][:prefix]) for field in left.files)
    for name, cap in (("CONTACTS", prefix+1), ("SENSORS", prefix//5+1)):
        with gzip.open(vehicle[0] / f"{name}.json.gz", "rt") as left, gzip.open(
            vehicle[1] / f"{name}.json.gz", "rt"
        ) as right:
            assert json.load(left)[:cap] == json.load(right)[:cap], name
    return {"first_different_request_native": change, "same_measured_prefix_native": prefix,
            "same_full_initial_state_and_first_frame": True, "request_control_columns_exact": True}


def main():
    assert os.sched_getaffinity(0) == {2}
    pair = load("phase_v2372_b_entry", ROOT / "experiments/v2368_b_prospective_pair/run.py")
    read, write = pair.ref.read, pair.online.branch.write
    proof = read(OUT / "SOURCE_READBACK.json")
    assert all(pair.online.branch.sha(ROOT / name) == digest for name, digest in proof["files"].items())
    short, long = (ORIGINAL / KEY / method / "drive" for method in ("SHORT", "LONG"))
    assert all(read(path / f"{check}.json")["passed"] for path in (short, long) for check in ("REPLAY", "INDEPENDENT_AUDIT"))
    assert read(short / "TRAJECTORY_AUDIT.json")["passed"]
    assert read(long / "FAILURE.json")["actual_native"] == 7780
    scratch = OUT / "AUDIT_INPUT"
    scratch.mkdir(exist_ok=False)
    for name in ("vehicle", "CAPABILITY_SUMMARY.json", "CAUSAL_DECISIONS.jsonl", "LONG_ATTEMPTS.jsonl", "LONG_CERTIFICATE.json"):
        (scratch / name).symlink_to(long / name)
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for name, digest in read(OUT / "ACTUAL_INPUTS.json").items():
            assert pair.online.branch.sha(ROOT / name) == digest, name
        causal = check_long(scratch, pair)
        assert causal["passed"]
        common = compare_traces(short, long, read, causal["trigger_native"])
        task = read(ORIGINAL / "CANDIDATE_TASKS.json")["tasks"][KEY]
        with np.load(long / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
            q, v = trace["qpos"][-1], trace["qvel"][-1]
            yaw = math.atan2(2*(q[3]*q[6]+q[4]*q[5]), 1-2*(q[5]**2+q[6]**2))
            distance = math.dist(q[:2], task["goal_xy"])
            heading = abs(math.remainder(yaw-task["goal_yaw"], math.tau))
            speed = float(np.linalg.norm(v[:2]))
            metrics = {"goal_distance_m": distance, "heading_error_rad": heading, "final_translation_speed_m_s": speed,
                "development_pose_arrival": distance <= .45 and heading <= .15 and speed <= .03,
                "minimum_actual_clearance_m": float(trace["clearance"].min()), "actual_native": len(trace["qpos"]),
                "stop_native": causal["actual_stop_native"]}
    write(OUT / "drive/RESULT.json", {"passed": True, "causal_audit": causal, "paired_prefix": common,
          "physical_terminal_from_original_long_trace": metrics, "original_technical_censor_preserved": True,
          "new_physical_steps": 0, "new_formal_tasks": 0})


if __name__ == "__main__":
    main()
