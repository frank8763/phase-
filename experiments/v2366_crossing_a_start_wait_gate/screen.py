"""Check an observation-first wait against the actual A reference history."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2366_crossing_a_start_wait_gate"
SOURCE = ROOT / "runs/v2362_crossing_a_second_visible_reference/visible_crossing_A/REFERENCE/drive"
TICKS = (0, 500, 1000, 1500, 2000, 2500, 3000)
PULSE = 3000
spec = importlib.util.spec_from_file_location("phase_v2366_causal_tubes", ROOT / "experiments/v2360_crossing_a_forecast_attribution/screen.py")
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
screen, ref = prior.screen, prior.ref


def actual_clearance(states, actor, radius):
    delta = actor-states[:, :2]
    c, s = np.cos(states[:, 2]), np.sin(states[:, 2])
    outside = abs(np.column_stack((delta[:, 0]*c+delta[:, 1]*s, -delta[:, 0]*s+delta[:, 1]*c)))-[.44, .375]
    return float((np.linalg.norm(np.maximum(outside, 0), axis=1)+np.minimum(outside.max(axis=1), 0)-radius).min()-.002)


def assess(gate, origin, stamp, tick, actual):
    variants = {}
    for pulse in (0, PULSE):
        states, control, legal = screen.predict(gate.setup, origin, pulse)
        assert len(states) == pulse+2201 and len(control) == pulse+2200
        cells = np.asarray(gate.estimate["outer_state_cells"])
        offsets = np.arange(len(states))*.01
        choices = screen.outer(cells, offsets, gate.history, stamp)
        static = float(screen.pose_values(gate.footprint, states[:, :3]).min()-.002)
        truth = actual[tick:tick+len(states)]
        assert len(truth) == len(states)
        forecasts = {}
        for name, (lo, hi) in choices.items():
            dynamic = float(screen.GEOMETRY.dynamic_lower(screen.motion_tracker, gate.footprint, states[:, :3], lo, hi).min()-.002)
            excess = np.min(np.max(np.maximum(lo-truth[:, None], truth[:, None]-hi), axis=2), axis=1)
            coverage = max(0., float(excess.max()))
            forecasts[name] = {"dynamic_m": dynamic, "covered": coverage <= 1e-7,
                               "admitted": legal and min(static, dynamic) >= screen.KERNEL.REQUIRED and coverage <= 1e-7}
        variants[str(pulse)] = {"static_m": static, "legal_and_settled": legal,
            "offline_actual_actor_minimum_m": actual_clearance(states, truth, .1), "forecasts": forecasts,
            "state_sha256": screen.digest(states), "ctrl_sha256": screen.digest(control)}
    return variants


def check():
    setup = ref.read(SOURCE / "vehicle/SETUP.json")
    assert setup["actor"]["radius_m"] == .1 and ref.read(SOURCE / "RESULT.json")["development_pose_arrival"]
    goal = np.asarray(ref.read(SOURCE.parents[2] / "TASKS.json")["tasks"]["visible_crossing_A"]["goal_xy"])
    with gzip.open(SOURCE / "vehicle/SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    commands = ref.read(SOURCE / "vehicle/BODY_COMMANDS.json")
    assert all(row[1:3] == [0., 0.] for row in commands[:TICKS[-1]])
    gate = prior.PeriodicMemory(setup)
    allocator = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, gate.setup)
    checks, index = [], 0
    with np.load(SOURCE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as native, np.load(
        SOURCE / "vehicle/INITIAL_STATE.npz", allow_pickle=False,
    ) as reset:
        q, v, raw = native["qpos"], native["qvel"], native["ctrl"][:, setup["actuator_ids"]]
        actor_zero = reset["state"][-7:-5]
        actor = np.vstack((actor_zero, native["mocap_pos"][:, 0, :2]))
        assert np.linalg.norm(actor[0]-actor[1]) < .0008
        for packet in packets:
            tick = packet["native_tick"]
            if tick > TICKS[-1]:
                break
            gate.observe(packet)
            if tick not in TICKS:
                continue
            if gate.estimate is None:
                checks.append({"native_tick": tick, "no_causal_track": True})
                continue
            while index < tick:
                assert np.max(abs(allocator.compute(*commands[index][1:])-raw[index])) <= 1e-8, index
                index += 1
            nq, nv = q.shape[1], v.shape[1]
            q0 = q[tick-1] if tick else reset["state"][1:1+nq]
            v0 = v[tick-1] if tick else reset["state"][1+nq:1+nq+nv]
            origin = ref.origin_module.physical_origin(q0, v0, allocator)
            result = assess(gate, origin, packet["time"], tick, actor)
            checks.append({"native_tick": tick, "distance_to_goal_at_root_m": float(np.linalg.norm(q0[:2]-goal)), "actions": result})
    assert tuple(x["native_tick"] for x in checks) == TICKS
    first = {}
    for kind in ("bounded_speed_acceleration", "declared_periodic"):
        coverage_until = -1
        for row in checks:
            tick = row["native_tick"]
            if tick > 0 and tick > coverage_until:
                break
            options = row.get("actions", {})
            wait = options.get("0", {}).get("forecasts", {})
            swap = options.get(str(PULSE), {}).get("forecasts", {}).get(kind, {})
            # The periodic formulation also retains the original causal model
            # when the additional public structure gives no usable forecast.
            if any(item["admitted"] for label, item in wait.items() if label == kind or label == "bounded_speed_acceleration"):
                coverage_until = tick+2200
            if tick <= coverage_until and swap.get("admitted", False):
                first[kind] = tick
                break
        else:
            first[kind] = None
        first.setdefault(kind, None)
    return {"new_physical_steps": 0, "new_formal_tasks": 0, "first_admitted_departure_native": first, "checks": checks}


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {2}
    for name, expected in ref.read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = check()
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
