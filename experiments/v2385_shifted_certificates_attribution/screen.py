"""Compare causal and evaluator-only clearances on each registered long attempt."""
import fcntl
import gzip
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2385_shifted_certificates_attribution"
SOURCE = ROOT / "runs/v2382_shifted_crossing_pairs"


def actor_at(actor, times):
    phase = actor["omega_rad_s"]*times + actor["phase_rad"]
    return np.asarray(actor["anchor_xy"]) + (actor["amplitude_m"]*np.sin(phase))[:, None]*np.asarray(actor["axis_xy"])


def exact_adapter(ref, setup):
    ids = setup["actuator_ids"]
    names = ("left_front_steer_act", "right_front_steer_act", "left_rear_wheel_act", "right_rear_wheel_act")
    indices = dict(zip(names, ids, strict=True))
    limits = np.zeros((max(ids)+1, 2))
    limits[ids] = setup["limits"]
    model = SimpleNamespace(actuator_ctrlrange=limits, actuator_ctrllimited=np.ones(len(limits), dtype=bool))
    api = SimpleNamespace(mjtObj=SimpleNamespace(mjOBJ_ACTUATOR=0), mj_name2id=lambda _, __, key: indices[key])
    actuator = ref.PRODUCTION.Adapter(model, api, setup["dt"])
    assert np.array_equal(actuator.commands.rate/.08, setup["slew_per_second"])
    return actuator


def check(run, case):
    run.scoped(case)
    read = run.ref.read
    path = SOURCE / case / run.KEY / "LONG/drive"
    vehicle = path / "vehicle"
    setup = read(vehicle / "SETUP.json")
    task = read(SOURCE / case / "CANDIDATE_TASKS.json")["tasks"][run.KEY]
    actor = setup["actor"]
    gate = run.Gate(setup)
    actuator = exact_adapter(run.ref, setup)
    commands = read(vehicle / "BODY_COMMANDS.json")
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    log = [json.loads(line) for line in (path / "LONG_ATTEMPTS.jsonl").read_text().splitlines()]
    results = []
    command_index = scan_index = 0
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as raw:
        q, v, ctrl = raw["qpos"], raw["qvel"], raw["ctrl"][:, setup["actuator_ids"]]
        assert np.max(abs(actor_at(actor, raw["time"])-raw["mocap_pos"][:, 0, :2])) <= 1e-7
        for item in log:
            tick = item["native_tick"]
            while scans[scan_index]["native_tick"] <= tick:
                gate.observe(scans[scan_index])
                scan_index += 1
            while command_index < tick:
                applied = actuator.compute(*commands[command_index][1:])
                assert np.array_equal(applied, ctrl[command_index]), command_index
                command_index += 1
            origin = run.ref.origin_module.physical_origin(q[tick-1], v[tick-1], actuator)
            stamp = scans[scan_index-1]["time"]
            reproduced, states, lo, hi = run.online.branch.certificate(gate, origin, stamp)
            assert all(item[key] == val for key, val in reproduced.items()), tick
            truth = actor_at(actor, stamp+np.arange(len(states))*.01)
            delta = truth-states[:, :2]
            yaw = states[:, 2]
            cos, sin = np.cos(yaw), np.sin(yaw)
            local = np.column_stack((cos*delta[:, 0]+sin*delta[:, 1], -sin*delta[:, 0]+cos*delta[:, 1]))
            outside = abs(local)-np.array([.44, .375])
            errors = np.min(np.max(np.maximum(lo-truth[:, None], truth[:, None]-hi), axis=2), axis=1)
            actor_lower = np.linalg.norm(np.maximum(outside, 0), axis=1)+np.minimum(outside.max(axis=1), 0)-actor["radius_m"]-.002
            results.append({"native_tick": tick, "same_original_certificate": True, "admitted": reproduced["admitted"],
                "static_lower_m": reproduced["static_m"], "causal_actor_lower_m": reproduced["actor_m"],
                "offline_true_actor_lower_m": float(actor_lower.min()), "required_m": reproduced["floor_m"],
                "first_minimum_actor_at_prediction_offset": int(actor_lower.argmin()),
                "truth_excess_outside_causal_forecast_m": max(0., float(errors.max())),
                "predicted_final_goal_distance_m": float(np.linalg.norm(states[-1, :2]-task["goal_xy"]))})
    return {"case": case, "attempts": results, "actual_long_arm": read(path / "RESULT.json")}


def main():
    assert os.sched_getaffinity(0) == {2}
    spec = importlib.util.spec_from_file_location("phase_v2385_actual_controller", ROOT / "experiments/v2382_shifted_crossing_pairs/run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    source = run.ref.read(OUT / "SOURCE_READBACK.json")
    assert all(run.online.branch.sha(ROOT / name) == digest for name, digest in source["files"].items())
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        values = [check(run, name) for name in run.CASES if (SOURCE / name / "PAIR/drive/RESULT.json").is_file()]
    output = {"cases": values, "truth_evaluation_only": True, "new_physical_steps": 0, "new_formal_tasks": 0}
    run.online.branch.write(OUT / "drive/RESULT.json", output)


if __name__ == "__main__":
    main()
