"""Evaluate the unchanged full-stop gate on the recorded oracle states."""
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2337_dynamic_reference_certificates"
sys.path[:0] = [str(ROOT / "experiments" / name) for name in (
    "v2315_adaptive_crossing", "v2331_dynamic_axis_ablation")]
from adaptive import BASE, PRODUCTION, PULSES, STOP, load
from gates import GATES

origin_module = load("v2337_physical_origin", ROOT / "experiments/v2315_adaptive_crossing/audit.py")
TICKS = (0, 1000, 2000, 2500, 3000, 3500, 4000, 4500, 5000, 5500)
SCOPES = {
    "pi_over_2": "v2299_visible_crossing_reference",
    "three_pi_over_2": "v2332_dynamic_alternate_phase",
}


def read(path):
    return json.loads(path.read_text())


def sample(batch):
    scope = ROOT / "runs" / batch / "visible_crossing_B/REFERENCE/drive"
    vehicle = scope / "vehicle"
    terminal = read(scope / "RESULT.json")
    assert terminal["development_pose_arrival"] and terminal["stop_native"] == STOP
    assert terminal["normal_native"] > max(TICKS)
    for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "ACTOR_AUDIT.json"):
        assert read(scope / name)["passed"]
    setup = read(vehicle / "SETUP.json")
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    commands = read(vehicle / "BODY_COMMANDS.json")
    gates = {name: gate(setup) for name, gate in GATES.items()}
    adapter = BASE.Metadata.make(PRODUCTION.Adapter, next(iter(gates.values())).setup)
    rows = []
    next_step = 0
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        vehicle / "INITIAL_STATE.npz", allow_pickle=False,
    ) as stored:
        q, v, ctrl = trace["qpos"], trace["qvel"], trace["ctrl"][:, setup["actuator_ids"]]
        for scan in scans:
            tick = scan["native_tick"]
            if tick > max(TICKS):
                break
            for gate in gates.values():
                gate.observe(scan)
            if tick not in TICKS:
                continue
            while next_step < tick:
                allocated = adapter.compute(*commands[next_step][1:])
                assert np.max(abs(allocated - ctrl[next_step])) <= 1e-8, next_step
                next_step += 1
            if tick:
                q0, v0 = q[tick-1], v[tick-1]
            else:
                nq, nv = q.shape[1], v.shape[1]
                q0, v0 = stored["state"][1:1+nq], stored["state"][1+nq:1+nq+nv]
            origin = origin_module.physical_origin(q0, v0, adapter)
            checks = {}
            for name, gate in gates.items():
                forecast = gate.bundle()
                checks[name] = {"tracked_age_s": forecast["track_age_s"] if forecast else None,
                                "certificates": [gate.try_pulse(origin, size, forecast)[0]
                                                 for size in (0, *sorted(PULSES))]}
            rows.append({"native_tick": tick, "reference_xy": q0[:2].tolist(), "methods": checks})
    assert tuple(row["native_tick"] for row in rows) == TICKS
    names = ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "ACTOR_AUDIT.json", "vehicle/SETUP.json",
             "vehicle/SENSORS.json.gz", "vehicle/BODY_COMMANDS.json", "vehicle/NATIVE_TRACE.npz",
             "vehicle/INITIAL_STATE.npz")
    return {"reference_result": terminal, "certified_samples": rows, "input_sha256": {
        str((scope / name).relative_to(ROOT)): hashlib.sha256((scope / name).read_bytes()).hexdigest()
        for name in names}}


def main():
    assert os.sched_getaffinity(0) == {2}
    proof = read(OUT / "SOURCE_READBACK.json")
    for name, digest in proof["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        report = {phase: sample(batch) for phase, batch in SCOPES.items()}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"new_physical_steps": 0, "full_stop_ticks": STOP, "new_formal_trials": 0,
                   "reference_certificates": report}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
