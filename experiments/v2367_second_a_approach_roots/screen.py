"""Distinguish reachable-refuge certification from causal entry to the approach."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2367_second_a_approach_roots"
spec = importlib.util.spec_from_file_location("phase_v2367_previous", ROOT / "experiments/v2366_crossing_a_start_wait_gate/screen.py")
last = importlib.util.module_from_spec(spec)
spec.loader.exec_module(last)
prior, screen, ref = last.prior, last.screen, last.ref
SOURCE = last.SOURCE
prior.fixed.REF = SOURCE
screen.predict = prior.capture
screen.PULSES = (100, 2100, 2400)
TICKS = (3500, 3700, 3900)


def check():
    setup = ref.read(SOURCE / "vehicle/SETUP.json")
    commands = ref.read(SOURCE / "vehicle/BODY_COMMANDS.json")
    with gzip.open(SOURCE / "vehicle/SENSORS.json.gz", "rt") as open_file:
        packets = json.load(open_file)
    gate = prior.PeriodicMemory(setup)
    adapter = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, gate.setup)
    index, result = 0, []
    with np.load(SOURCE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        q, v, ctrl = trace["qpos"], trace["qvel"], trace["ctrl"][:, setup["actuator_ids"]]
        actor = trace["mocap_pos"][:, 0, :2]
        for packet in packets:
            tick = packet["native_tick"]
            if tick > TICKS[-1]:
                break
            gate.observe(packet)
            if tick not in TICKS:
                continue
            while index < tick:
                assert np.max(abs(adapter.compute(*commands[index][1:])-ctrl[index])) <= 1e-8, index
                index += 1
            origin = ref.origin_module.physical_origin(q[tick-1], v[tick-1], adapter)
            result.append(prior.evaluate(gate, origin, [], tick, packet["time"], actor))
    assert tuple(row["native_tick"] for row in result) == TICKS
    return {"new_physical_steps": 0, "new_formal_tasks": 0, "checks": result}


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {2}
    for name, sha in ref.read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = check()
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
