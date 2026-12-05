"""Ask whether the measured A stop later supports a new complete certificate."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2359_crossing_a_parked_retry_screen"
PAIR = ROOT / "runs/v2357_crossing_a_paired_commitment"
SHORT = PAIR / "visible_crossing_A/SHORT/drive"
REF = ROOT / "runs/v2356_crossing_a_visible_reference/visible_crossing_A/REFERENCE/drive"
spec = importlib.util.spec_from_file_location("phase_v2359_causal_predictor",
    ROOT / "experiments/v2345_crossing_causal_refuge_screen/screen.py")
screen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(screen)
screen.PULSES = (2100, 2400)
ref = screen.ref


def evaluate():
    assert ref.read(PAIR / "ASSIGNMENTS.json") == {"SHORT": "safety_refusal", "LONG": "safety_refusal"}
    assert ref.read(SHORT / "TRAJECTORY_AUDIT.json")["passed"] and ref.read(SHORT / "REPLAY.json")["passed"]
    terminal = ref.read(SHORT / "RESULT.json")
    setup = ref.read(SHORT / "vehicle/SETUP.json")
    assert setup["actor"] == ref.read(REF / "vehicle/SETUP.json")["actor"]
    with (SHORT / "CAUSAL_DECISIONS.jsonl").open() as stream:
        rows = [json.loads(row) for row in stream]
    brake_start = terminal["normal_native"]
    first = next(row["native_tick"] for row in rows if row["measured_settled"] and row["recovery_origin_before"] == brake_start)
    ticks = [first+offset for offset in (150, 300, 450, 600, 750)]
    assert ticks[-1] < brake_start+2200
    commands = ref.read(SHORT / "vehicle/BODY_COMMANDS.json")
    with gzip.open(SHORT / "vehicle/SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    gate = ref.GATES["RP-CCR-AXIS"](setup)
    allocator = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, gate.setup)
    index, results = 0, []
    with np.load(SHORT / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        REF / "vehicle/NATIVE_TRACE.npz", allow_pickle=False,
    ) as original:
        q, v = trace["qpos"], trace["qvel"]
        control = trace["ctrl"][:, setup["actuator_ids"]]
        actor = original["mocap_pos"][:, 0, :2]
        assert np.array_equal(trace["mocap_pos"], original["mocap_pos"][:len(q)])
        for packet in packets:
            tick = packet["native_tick"]
            if tick > ticks[-1]:
                break
            gate.observe(packet)
            if tick not in ticks:
                continue
            while index < tick:
                assert np.max(abs(allocator.compute(*commands[index][1:])-control[index])) <= 1e-8, index
                index += 1
            assert np.max(np.linalg.norm(v[tick-50:tick, :2], axis=1)) <= .03
            origin = ref.origin_module.physical_origin(q[tick-1], v[tick-1], allocator)
            results.append(screen.evaluate(gate, origin, [], tick, packet["time"], actor))
    assert [entry["native_tick"] for entry in results] == ticks
    return {"new_physical_steps": 0, "new_formal_tasks": 0, "old_brake_begin_native": brake_start,
            "first_measured_settled_native": first, "checks": results}


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {2}
    for name, expected in ref.read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = evaluate()
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
