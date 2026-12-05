"""Select the first causal long-commitment trigger on two saved full histories."""
import fcntl
import gzip
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2349_causal_commitment_trigger"
spec = importlib.util.spec_from_file_location("phase_v2349_recovery_roots",
    ROOT / "experiments/v2347_crossing_causal_recovery_roots/screen.py")
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
screen = prior.screen
screen.PULSES = (2100,)
ref = screen.ref


def eligible_origins(decisions):
    first_settled_by_origin = set()
    selected = []
    for row in decisions:
        begin = row["recovery_origin_before"]
        if begin is None or not row["measured_settled"] or begin in first_settled_by_origin:
            continue
        first_settled_by_origin.add(begin)
        if row["selected"] == "RESERVED_BRAKE" and row["qualification_error"] is None and row["forecast"] is not None:
            selected.append(row["native_tick"])
    return selected


def sample(phase, name):
    root = ROOT / "runs" / name / "visible_crossing_B/RP-CCR-AXIS/drive"
    oracle = ROOT / "runs" / ref.SCOPES[phase] / "visible_crossing_B/REFERENCE/drive"
    setup = ref.read(root / "vehicle/SETUP.json")
    assert setup["actor"] == ref.read(oracle / "vehicle/SETUP.json")["actor"]
    assert all(ref.read(root / f"{key}.json")["passed"] for key in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"))
    decisions = [json.loads(row) for row in (root / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()]
    ticks = eligible_origins(decisions)
    if not ticks:
        return {"checks": [], "first_admitted_native": None}
    with gzip.open(root / "vehicle/SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    commands = ref.read(root / "vehicle/BODY_COMMANDS.json")
    gate = ref.GATES["RP-CCR-AXIS"](setup)
    allocator = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, gate.setup)
    source = {row["native_tick"]: row for row in decisions}
    index, results = 0, []
    with np.load(root / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as saved, np.load(
        oracle / "vehicle/NATIVE_TRACE.npz", allow_pickle=False,
    ) as reference:
        q, v, ctrl = saved["qpos"], saved["qvel"], saved["ctrl"][:, setup["actuator_ids"]]
        assert np.array_equal(saved["mocap_pos"], reference["mocap_pos"][:len(q)])
        for packet in packets:
            tick = packet["native_tick"]
            if tick > ticks[-1]:
                break
            gate.observe(packet)
            if tick not in ticks:
                continue
            while index < tick:
                assert np.max(abs(allocator.compute(*commands[index][1:])-ctrl[index])) <= 1e-8, index
                index += 1
            state = ref.origin_module.physical_origin(q[tick-1], v[tick-1], allocator)
            assert all(np.allclose(state[key], source[tick]["origin"][key], rtol=0, atol=1e-8)
                       for key in ("state", "last_ctrl", "integral")), tick
            evaluated = screen.evaluate(gate, state, [], tick, packet["time"], reference["mocap_pos"][:, 0, :2])
            results.append(evaluated)
    assert [row["native_tick"] for row in results] == ticks
    first_admitted = next((row["native_tick"] for row in results if
        row["checks"][0]["forecast_variants"]["bounded_speed_acceleration"]["qualified"]), None)
    return {"checks": results, "first_admitted_native": first_admitted}


def main():
    assert os.sched_getaffinity(0) == {2}
    proof = ref.read(OUT / "SOURCE_READBACK.json")
    for path, expected in proof["files"].items():
        assert prior.sha(ROOT / path) == expected
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = {phase: sample(phase, scope) for phase, scope in prior.ORIGINS.items()}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"new_physical_steps": 0, "formal_tasks": 0, "phases": result}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
