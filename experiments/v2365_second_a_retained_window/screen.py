"""Screen later measured parking frames on the second A trajectory."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2365_second_a_retained_window"
PAIR = ROOT / "runs/v2363_crossing_a_second_paired_commitment"
SHORT = PAIR / "visible_crossing_A/SHORT/drive"
REF = ROOT / "runs/v2362_crossing_a_second_visible_reference/visible_crossing_A/REFERENCE/drive"
spec = importlib.util.spec_from_file_location("phase_v2365_saved_attribution",
    ROOT / "experiments/v2360_crossing_a_forecast_attribution/screen.py")
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
ref, screen = prior.ref, prior.screen
screen.PULSES = (2100, 2400)
screen.predict = prior.capture
prior.fixed.REF = REF


def evaluate():
    assert ref.read(PAIR / "ASSIGNMENTS.json") == {"SHORT": "safety_refusal", "LONG": "safety_refusal"}
    setup = ref.read(SHORT / "vehicle/SETUP.json")
    assert setup["actor"] == ref.read(REF / "vehicle/SETUP.json")["actor"]
    brake = ref.read(SHORT / "RESULT.json")["normal_native"]
    with (SHORT / "CAUSAL_DECISIONS.jsonl").open() as stream:
        decisions = [json.loads(line) for line in stream]
    stopped = next(row["native_tick"] for row in decisions if row["measured_settled"] and row["recovery_origin_before"] == brake)
    ticks = [stopped+delta for delta in range(400, 2001, 400)]
    assert stopped == 800 and ticks[-1] < brake+2200
    commands = ref.read(SHORT / "vehicle/BODY_COMMANDS.json")
    with gzip.open(SHORT / "vehicle/SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    gate = prior.PeriodicMemory(setup)
    allocator = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, gate.setup)
    index, results = 0, []
    with np.load(SHORT / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as actual, np.load(
        REF / "vehicle/NATIVE_TRACE.npz", allow_pickle=False,
    ) as original:
        q, v, controls = actual["qpos"], actual["qvel"], actual["ctrl"][:, setup["actuator_ids"]]
        actor = original["mocap_pos"][:, 0, :2]
        assert np.array_equal(actual["mocap_pos"][:, 0, :2], actor[:len(q)])
        for packet in packets:
            tick = packet["native_tick"]
            if tick > ticks[-1]:
                break
            gate.observe(packet)
            if tick not in ticks:
                continue
            while index < tick:
                assert np.max(abs(allocator.compute(*commands[index][1:])-controls[index])) <= 1e-8, index
                index += 1
            assert np.max(np.linalg.norm(v[tick-50:tick, :2], axis=1)) <= .03
            origin = ref.origin_module.physical_origin(q[tick-1], v[tick-1], allocator)
            results.append(prior.evaluate(gate, origin, [], tick, packet["time"], actor))
    assert [x["native_tick"] for x in results] == ticks
    return {"new_physical_steps": 0, "new_formal_tasks": 0, "original_brake_start_native": brake,
            "original_first_settled_native": stopped, "checks": results}


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {2}
    for name, expected in ref.read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        results = evaluate()
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump(results, stream, indent=2, allow_nan=False)
        stream.write("\n")
