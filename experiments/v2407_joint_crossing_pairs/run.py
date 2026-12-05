"""Execute the frozen broad and dense commitments on the held-out pairing."""
import fcntl
import importlib.util
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
OUT = ROOT / "runs/v2407_joint_crossing_pairs"
PARENT = ROOT / "runs/v2406_joint_crossing_references"
ARMS = ("LONG", "DENSE")
STOP = 2200


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dense = load("phase_v2407_frozen_dense", EXP / "v2390_dense_causal_prospective/run.py")
standard = dense.original
online, ref, entry, KEY = standard.online, standard.ref, standard.entry, standard.KEY
standard.OUT, standard.PARENT, standard.HERE, standard.ARMS = OUT, PARENT, HERE, ARMS
scoped = standard.scoped
original_execute = standard.execute
original_gate = standard.Gate
broad_certificate = online.branch.certificate


def execute(vehicle, gate, output, task, arm):
    if arm == "DENSE":
        gate.task = task
        online.branch.certificate = dense.certificate
        online.branch.PULSE = dense.PULSES[0]
    return original_execute(vehicle, gate, output, task, "LONG")


def compare(case):
    scoped(case)
    admission = ref.read(entry.OUT / "ADMISSION_READBACK.json")
    assert all(online.branch.sha(ROOT / name) == digest for name, digest in admission["files"].items())
    scopes = {arm: entry.OUT / KEY / arm / "drive" for arm in ARMS}
    for path in scopes.values():
        assert all(ref.read(path / f"{name}.json")["passed"] for name in (
            "REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"))
    equality = load("phase_v2407_trace_equality", EXP / "v2372_b_allocator_exact_audit/audit.py")
    broad, narrow = scopes.values()
    cmds = [ref.read(path / "vehicle/BODY_COMMANDS.json") for path in (broad, narrow)]
    first_change = next((i for i, (before, after) in enumerate(zip(*cmds)) if before[1:] != after[1:]), None)
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        prefix = equality.compare_traces(broad, narrow, ref.read, first_change)
    certificates = {}
    for arm, path in scopes.items():
        file = path / "LONG_CERTIFICATE.json"
        certificates[arm] = ref.read(file) if file.is_file() else None
    online.branch.write(entry.OUT / "PAIR/drive/RESULT.json", {
        "passed": True, "shared_prefix": prefix, "certificates": certificates,
        "arms": {arm: ref.read(path / "RESULT.json") for arm, path in scopes.items()},
        "new_formal_tasks": 0,
    })


if __name__ == "__main__":
    case, operation = sys.argv[1:]
    assert os.sched_getaffinity(0) == {2}
    if operation == "compare":
        compare(case)
    else:
        if operation == "DENSE":
            standard.Gate = dense.Gate
        standard.execute = execute
        standard.main()
