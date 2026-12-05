"""Reacquire from the same measured pause without advancing the plant."""
import fcntl
import hashlib
import json
import os

import numpy as np

from recovery import AdaptiveGate, ROOT, STOP, choose, settled, HORIZON
from adaptive import BASE, PRODUCTION, SCORER, load

OUT = ROOT / "runs/v2317_crossing_reacquire"
PARENT = ROOT / "runs/v2315_adaptive_crossing/visible_crossing_B/REFERENCE/drive"
AUDITOR = load("v2315_audit_state", ROOT / "experiments/v2315_adaptive_crossing/audit.py")


def read(path):
    return json.loads(path.read_text())


def main():
    assert os.sched_getaffinity(0) == {2}
    v2316 = ROOT / "runs/v2316_adaptive_poststop/RESULT.json"
    proof = read(v2316)["summary"]["fixed_x_history"]
    selected = proof["first_new_forward"]
    assert selected["after_brake_started_native"] == 325 and proof["evaluated_coverage_violations"] == 0
    previous = json.loads((PARENT / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()[-1])
    assert previous["native_tick"] == 1070 and previous["certified_until_native"] >= 1070+STOP
    setup_path = PARENT / "vehicle/SETUP.json"
    scans_path = PARENT / "vehicle/SENSORS.json.gz"
    native_path = PARENT / "vehicle/NATIVE_TRACE.npz"
    inputs = [setup_path, scans_path, native_path, v2316, PARENT / "CAUSAL_DECISIONS.jsonl",
              ROOT / "runs/phase-v2315-adaptive-causal-crossing-b-20261205-transport/REMOTE_CLOSURE.json"]
    setup = read(setup_path)
    assert read(inputs[-1])["verified_members"] > 0
    scans = SCORER.load_scans(scans_path)
    gate = AdaptiveGate(setup)
    memory = BASE.Metadata.make(PRODUCTION.Adapter, gate.setup)
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with np.load(native_path, allow_pickle=False) as trace:
            q, v, ctrl = trace["qpos"], trace["qvel"], trace["ctrl"]
        before = []
        resumed = None
        for scan in scans:
            gate.observe(scan)
            tick = scan["native_tick"]
            offset = tick-1070
            if offset < 50 or offset % 25 or not settled(v[tick-50:tick]):
                continue
            assert tick <= 1070+STOP
            memory.last = ctrl[tick-1, setup["actuator_ids"]].copy()
            memory.integral = 0.
            origin = AUDITOR.physical_origin(q[tick-1], v[tick-1], memory)
            action, size, attempts, hold, _ = choose(gate, origin, gate.bundle(), 8500-tick, True)
            before.append({"tick": tick, "hold_qualified": hold["admitted"], "action": action})
            if action == "FORWARD":
                resumed = {"native_tick": tick, "forward_native": size,
                           "hold_lower_m": hold["minimum_raw_m"], "forward_lower_m": attempts[-1]["minimum_raw_m"]}
                assert tick == selected["native_tick"] and size == 5 and HORIZON-size >= STOP
                assert abs(attempts[-1]["minimum_raw_m"]-selected["modes"]["fixed_x_history"]["forward_minimum_m"]) <= 1e-10
                break
        assert resumed is not None
    report = {"passed": True, "physical_steps": 0, "tested_prior_pause": before, "first_reacquisition": resumed,
              "input_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                               for path in inputs}}
    with (OUT / "PREFLIGHT.json").open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(report)


if __name__ == "__main__":
    main()
