"""Evaluate the refined tube on the single frozen A motion."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

from tube import bounds

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2361_crossing_periodic_constraint_tube"
TICK, PULSE = 3555, 2400
spec = importlib.util.spec_from_file_location("phase_v2361_periodic_predecessor",
    ROOT / "experiments/v2360_crossing_a_forecast_attribution/screen.py")
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
fixed, screen, ref = prior.fixed, prior.screen, prior.ref


def check():
    setup = ref.read(fixed.SHORT / "vehicle/SETUP.json")
    gate = prior.PeriodicMemory(setup)
    allocator = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, gate.setup)
    commands = ref.read(fixed.SHORT / "vehicle/BODY_COMMANDS.json")
    with gzip.open(fixed.SHORT / "vehicle/SENSORS.json.gz", "rt") as source:
        packets = json.load(source)
    for packet in packets[:TICK//5+1]:
        gate.observe(packet)
    assert packet["native_tick"] == TICK and gate.estimate is not None
    screen.PULSES = (PULSE,)
    screen.predict = prior.capture
    screen.periodic.bounds = bounds
    with np.load(fixed.SHORT / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        fixed.REF / "vehicle/NATIVE_TRACE.npz", allow_pickle=False,
    ) as oracle:
        control = trace["ctrl"][:TICK, setup["actuator_ids"]]
        for index, row in enumerate(commands[:TICK]):
            assert np.max(abs(allocator.compute(*row[1:])-control[index])) <= 1e-8, index
        origin = ref.origin_module.physical_origin(trace["qpos"][TICK-1], trace["qvel"][TICK-1], allocator)
        future_actor = oracle["mocap_pos"][:, 0, :2]
        assert np.array_equal(trace["mocap_pos"][:, 0, :2], future_actor[:len(trace["time"])])
        new = prior.evaluate(gate, origin, [], TICK, packet["time"], future_actor)["checks"][0]
    previous = ref.read(ROOT / "runs/v2360_crossing_a_forecast_attribution/drive/RESULT.json")
    previous_row = next(row for row in previous["checks"] if row["native_tick"] == TICK)
    old = next(item for item in previous_row["checks"] if item["pulse_native"] == PULSE)
    assert all(new[key] == old[key] for key in ("rollout_state_sha256", "rollout_ctrl_sha256", "offline_actual_actor_minimum_m"))
    broad = "bounded_speed_acceleration"
    assert new["forecast_variants"][broad] == old["forecast_variants"][broad]
    return {"native_tick": TICK, "pulse_native": PULSE, "new_physical_steps": 0, "new_formal_tasks": 0,
            "periodic_class_assumed": True, "old_result": old, "refined_result": new}


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {2}
    for name, expected in ref.read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        value = check()
    with (OUT / "drive/RESULT.json").open("x") as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write("\n")
