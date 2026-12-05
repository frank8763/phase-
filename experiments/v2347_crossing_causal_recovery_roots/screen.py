"""Compare commitments from the prior controllers' actual parked failures."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2347_crossing_causal_recovery_roots"
ORIGINS = {"pi_over_2": "v2335_dynamic_axis_audit_recovery", "three_pi_over_2": "v2332_dynamic_alternate_phase"}
spec = importlib.util.spec_from_file_location("phase_v2347_causal_screen",
    ROOT / "experiments/v2345_crossing_causal_refuge_screen/screen.py")
screen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(screen)
ref = screen.ref
screen.PULSES = (100, 2100)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sample(phase, batch):
    scope = ROOT / "runs" / batch / "visible_crossing_B/RP-CCR-AXIS/drive"
    oracle = ROOT / "runs" / ref.SCOPES[phase] / "visible_crossing_B/REFERENCE/drive"
    setup = ref.read(scope / "vehicle/SETUP.json")
    true_setup = ref.read(oracle / "vehicle/SETUP.json")
    assert setup["actor"] == true_setup["actor"]
    verdict = ref.read(scope / "RESULT.json")
    assert verdict["termination"] == "RESERVED_STOP_EXHAUSTED" and verdict["full_stop_complete"]
    assert all(ref.read(scope / f"{name}.json")["passed"] for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"))
    decisions = [json.loads(row) for row in (scope / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()]
    origin = verdict["normal_native"]
    first = next(row["native_tick"] for row in decisions if row["measured_settled"] and row["recovery_origin_before"] == origin)
    ticks = tuple(first+offset for offset in (0, 100, 200))
    assert all(tick % 5 == 0 and origin < tick < origin+2200 for tick in ticks)
    with gzip.open(scope / "vehicle/SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    commands = ref.read(scope / "vehicle/BODY_COMMANDS.json")
    gate = ref.GATES["RP-CCR-AXIS"](setup)
    allocator = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, gate.setup)
    history, results = [], []
    native = 0
    with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
        oracle / "vehicle/NATIVE_TRACE.npz", allow_pickle=False,
    ) as reference:
        q, v, ctrl = data["qpos"], data["qvel"], data["ctrl"][:, setup["actuator_ids"]]
        actor = reference["mocap_pos"][:, 0, :2]
        assert np.array_equal(data["mocap_pos"], reference["mocap_pos"][:len(q)])
        for packet in packets:
            tick = packet["native_tick"]
            if tick > ticks[-1]:
                break
            gate.observe(packet)
            if tick % 250 == 0 and gate.estimate is not None:
                cells = np.asarray(gate.estimate["outer_state_cells"])
                history.append((packet["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
            if tick not in ticks:
                continue
            while native < tick:
                assert np.max(abs(allocator.compute(*commands[native][1:])-ctrl[native])) <= 1e-8, native
                native += 1
            state = ref.origin_module.physical_origin(q[tick-1], v[tick-1], allocator)
            assert np.linalg.norm(v[tick-50:tick, :2], axis=1).max() <= .03
            results.append(screen.evaluate(gate, state, history, tick, packet["time"], actor))
    assert tuple(row["native_tick"] for row in results) == ticks
    files = (scope / "vehicle/NATIVE_TRACE.npz", oracle / "vehicle/NATIVE_TRACE.npz", scope / "vehicle/SENSORS.json.gz",
             scope / "CAUSAL_DECISIONS.jsonl", scope / "vehicle/BODY_COMMANDS.json")
    return {"original_brake_native": origin, "first_settled_native": first, "checks": results,
            "input_sha256": {str(path.relative_to(ROOT)): sha(path) for path in files}}


def main():
    assert os.sched_getaffinity(0) == {2}
    frozen = ref.read(OUT / "SOURCE_READBACK.json")
    for path, expected in frozen["files"].items():
        assert sha(ROOT / path) == expected, path
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = {phase: sample(phase, name) for phase, name in ORIGINS.items()}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"new_physical_steps": 0, "formal_tasks": 0, "phases": result}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
