"""Check the shared causal initial gate on the held-out A reference."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2354_fresh_crossing_a_entry_screen"
REFERENCE = ROOT / "runs/v2353_fresh_crossing_a_reference/visible_crossing_A/REFERENCE/drive"
TICKS = (0, 715, 750, 1000)
spec = importlib.util.spec_from_file_location("phase_v2354_reference_support",
    ROOT / "experiments/v2337_dynamic_reference_certificates/screen.py")
ref = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ref)


def check():
    assert ref.read(REFERENCE / "RESULT.json")["development_pose_arrival"]
    setup = ref.read(REFERENCE / "vehicle/SETUP.json")
    with gzip.open(REFERENCE / "vehicle/SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    commands = ref.read(REFERENCE / "vehicle/BODY_COMMANDS.json")
    gate = ref.GATES["RP-CCR-AXIS"](setup)
    allocator = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, gate.setup)
    first, index, checks = None, 0, []
    with np.load(REFERENCE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        REFERENCE / "vehicle/INITIAL_STATE.npz", allow_pickle=False,
    ) as reset:
        q, v, ctrl = trace["qpos"], trace["qvel"], trace["ctrl"][:, setup["actuator_ids"]]
        for packet in packets:
            tick = packet["native_tick"]
            if tick > TICKS[-1]:
                break
            gate.observe(packet)
            if first is None and gate.estimate is not None:
                first = tick
            if tick not in TICKS:
                continue
            while index < tick:
                assert np.max(abs(allocator.compute(*commands[index][1:])-ctrl[index])) <= 1e-8, index
                index += 1
            nq, nv = q.shape[1], v.shape[1]
            q0 = q[tick-1] if tick else reset["state"][1:1+nq]
            v0 = v[tick-1] if tick else reset["state"][1+nq:1+nq+nv]
            origin = ref.origin_module.physical_origin(q0, v0, allocator)
            forecast = gate.bundle()
            checks.append({"native_tick": tick, "causal_track_available": forecast is not None,
                           "hold_certificate": gate.try_pulse(origin, 0, forecast)[0],
                           "short_forward_certificate": gate.try_pulse(origin, 100, forecast)[0]})
    assert tuple(row["native_tick"] for row in checks) == TICKS
    return {"new_physical_steps": 0, "new_formal_tasks": 0, "first_causal_track_native": first,
            "common_first_hold_admitted": checks[0]["hold_certificate"]["admitted"], "checks": checks}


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
