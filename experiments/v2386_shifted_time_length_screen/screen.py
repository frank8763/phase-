"""Test the full fixed waiting-time and pulse-length grid on actual short-arm roots."""
import fcntl
import gzip
import importlib.util
import json
import math
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2386_shifted_time_length_screen"
PARENT = ROOT / "runs/v2382_shifted_crossing_pairs"
OFFSETS = (0, 300, 600, 900, 1200, 1500, 1800)
PULSES = (1600, 2100, 2600, 3100)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(run, exact, case):
    run.scoped(case)
    read = run.ref.read
    scope = PARENT / case / run.KEY / "SHORT/drive"
    task = read(PARENT / case / "CANDIDATE_TASKS.json")["tasks"][run.KEY]
    terminal = read(scope / "RESULT.json")
    assert terminal["termination"] == "RESERVED_STOP_EXHAUSTED"
    assert all(read(scope / f"{audit}.json")["passed"] for audit in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"))
    brake = terminal["normal_native"]
    decisions = [json.loads(line) for line in (scope / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()]
    first = next(record["native_tick"] for record in decisions if record["measured_settled"] and record["recovery_origin_before"] == brake)
    ticks = tuple(first+offset for offset in OFFSETS if first+offset < brake+2200)
    source = scope / "vehicle"
    setup = read(source / "SETUP.json")
    gate = run.Gate(setup)
    actuator = exact.exact_adapter(run.ref, setup)
    commands = read(source / "BODY_COMMANDS.json")
    with gzip.open(source / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    attempts = []
    index = 0
    original_pulse = run.online.branch.PULSE
    with np.load(source / "NATIVE_TRACE.npz", allow_pickle=False) as saved:
        q, v, ctrl = saved["qpos"], saved["qvel"], saved["ctrl"][:, setup["actuator_ids"]]
        assert np.max(abs(exact.actor_at(setup["actor"], saved["time"])-saved["mocap_pos"][:, 0, :2])) <= 1e-7
        try:
            for scan in scans:
                tick = scan["native_tick"]
                if tick > ticks[-1]:
                    break
                gate.observe(scan)
                if tick not in ticks:
                    continue
                while index < tick:
                    assert np.array_equal(actuator.compute(*commands[index][1:]), ctrl[index]), index
                    index += 1
                assert run.online.rules.settled(v[tick-run.online.rules.SETTLED_WINDOW:tick])
                origin = run.ref.origin_module.physical_origin(q[tick-1], v[tick-1], actuator)
                for pulse in PULSES:
                    run.online.branch.PULSE = pulse
                    cert, states, lo, hi = run.online.branch.certificate(gate, origin, scan["time"])
                    distance = math.dist(states[-1, :2], task["goal_xy"])
                    angle = abs(math.remainder(float(states[-1, 2])-task["goal_yaw"], math.tau))
                    endpoint = distance <= .45 and angle <= .15
                    actor = exact.actor_at(setup["actor"], scan["time"]+np.arange(len(states))*.01)
                    outside = np.min(np.max(np.maximum(lo-actor[:, None], actor[:, None]-hi), axis=2), axis=1)
                    delta = actor-states[:, :2]
                    c, s = np.cos(states[:, 2]), np.sin(states[:, 2])
                    offset = abs(np.column_stack((c*delta[:, 0]+s*delta[:, 1], -s*delta[:, 0]+c*delta[:, 1]))) - [.44, .375]
                    actual_actor = np.linalg.norm(np.maximum(offset, 0.), axis=1)+np.minimum(offset.max(axis=1), 0.)-.102
                    attempts.append({"native_tick": tick, "pulse_native": pulse, "certificate": cert,
                        "predicted_goal_distance_m": distance, "predicted_heading_error_rad": angle,
                        "predicted_pose_endpoint": endpoint, "causally_feasible_goal": cert["admitted"] and endpoint,
                        "offline_actor_clearance_m": float(actual_actor.min()),
                        "actor_forecast_excess_m": max(0., float(outside.max()))})
        finally:
            run.online.branch.PULSE = original_pulse
    assert len(attempts) == len(ticks)*len(PULSES)
    eligible = [item for item in attempts if item["causally_feasible_goal"]]
    return {"case": case, "first_measured_settled_native": first, "checked_ticks": ticks,
            "attempts": attempts, "first_causally_feasible_goal": eligible[0] if eligible else None}


def main():
    assert os.sched_getaffinity(0) == {2}
    run = load("phase_v2386_online", ROOT / "experiments/v2382_shifted_crossing_pairs/run.py")
    exact = load("phase_v2386_exact_allocator", ROOT / "experiments/v2385_shifted_certificates_attribution/screen.py")
    proof = run.ref.read(OUT / "SOURCE_READBACK.json")
    assert all(run.online.branch.sha(ROOT / path) == digest for path, digest in proof["files"].items())
    raw = run.ref.read(OUT / "INPUTS.json")
    assert all(run.online.branch.sha(ROOT / path) == digest for path, digest in raw.items())
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cases = [check(run, exact, case) for case in run.CASES]
    run.online.branch.write(OUT / "drive/RESULT.json", {"cases": cases, "new_physical_steps": 0,
         "new_formal_tasks": 0, "selection_used_actor_truth": False})


if __name__ == "__main__":
    main()
