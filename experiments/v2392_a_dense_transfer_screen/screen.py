"""Preserve the A negatives while testing prospective B policy transfer."""
import fcntl
import gzip
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2392_a_dense_transfer_screen"
CASES = ("v2357_crossing_a_paired_commitment", "v2363_crossing_a_second_paired_commitment")
OFFSETS = (0, 300, 600, 900, 1200, 1500, 1800)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(run, exact, case):
    root = ROOT / "runs" / case
    run.entry.OUT = root
    scope = root / "visible_crossing_A/SHORT/drive"
    read = run.ref.read
    vehicle = scope / "vehicle"
    setup = read(vehicle / "SETUP.json")
    actor = setup["actor"]
    terminal = read(scope / "RESULT.json")
    assert terminal["termination"] == "RESERVED_STOP_EXHAUSTED"
    assert all(read(scope / f"{audit}.json")["passed"] for audit in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"))
    normal = terminal["normal_native"]
    decisions = [json.loads(line) for line in (scope / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()]
    settled = next(row["native_tick"] for row in decisions if row["measured_settled"] and row["recovery_origin_before"] == normal)
    ticks = tuple(settled+offset for offset in OFFSETS if settled+offset < normal+2200)
    gate = run.Gate(setup)
    gate.task = read(root / "CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    actuator = exact.exact_adapter(run.ref, setup)
    commands = read(vehicle / "BODY_COMMANDS.json")
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    index = 0
    report = []
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as data:
        q, v, ctrl = data["qpos"], data["qvel"], data["ctrl"][:, setup["actuator_ids"]]
        assert np.max(abs(exact.actor_at(actor, data["time"])-data["mocap_pos"][:, 0, :2])) <= 1e-7
        for scan in scans:
            tick = scan["native_tick"]
            if tick > ticks[-1]:
                break
            gate.observe(scan)
            if tick not in ticks:
                continue
            while index < tick:
                assert np.array_equal(actuator.compute(*commands[index][1:]), ctrl[index]), index
                index += 1
            assert run.online.rules.settled(v[tick-run.online.rules.SETTLED_WINDOW:tick])
            origin = run.ref.origin_module.physical_origin(q[tick-1], v[tick-1], actuator)
            cert, poses, lo, hi = run.certificate(gate, origin, scan["time"])
            truth = exact.actor_at(actor, scan["time"]+.01*np.arange(len(poses)))
            over = np.min(np.max(np.maximum(lo-truth[:, None], truth[:, None]-hi), axis=2), axis=1)
            coverage = max(0., float(over.max()))
            report.append({"native_tick": tick, "certificate": cert, "offline_coverage_excess_m": coverage})
    assert tuple(row["native_tick"] for row in report) == ticks
    return {"case": case, "measured_first_settled_native": settled, "checks": report,
            "dense_causal_goal_qualified_and_covered": [row["native_tick"] for row in report if row["certificate"]["admitted"]
                                                       and row["offline_coverage_excess_m"] <= 1e-7]}


def main():
    assert os.sched_getaffinity(0) == {2}
    run = load("phase_v2392_dense", ROOT / "experiments/v2390_dense_causal_prospective/run.py")
    exact = load("phase_v2392_exact", ROOT / "experiments/v2385_shifted_certificates_attribution/screen.py")
    proof = run.ref.read(OUT / "SOURCE_READBACK.json")
    assert all(run.online.branch.sha(ROOT / name) == digest for name, digest in proof["files"].items())
    raw = run.ref.read(OUT / "INPUTS.json")
    assert all(run.online.branch.sha(ROOT / name) == digest for name, digest in raw.items())
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = [check(run, exact, case) for case in CASES]
    run.online.branch.write(OUT / "drive/RESULT.json", {"cases": result, "no_prior_A_outcome_modified": True,
        "new_physical_steps": 0, "new_formal_tasks": 0})


if __name__ == "__main__":
    main()
