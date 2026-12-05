"""Run one whole-course static branch and its independent guard audit."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2330_static_terminal_alignment"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


offset = load("v2330_reuse_offset", ROOT / "experiments/v2328_global_static_entry_clearance/run_offset.py")
bank, fixed, entry, guard = offset.bank, offset.fixed, offset.entry, offset.guard
paired = entry.paired
drive = load("v2330_paired_drive", HERE / "paired_drive.py")
paired.drive = drive
METHODS = ("REFERENCE", *entry.METHODS)


def preflight(tasks):
    gate = fixed.ProductionGate(fixed.read(fixed.TESTS / "SETUP.json"))
    result = {}
    for key, task in tasks.items():
        yaw = task["start_yaw"]
        p = {"body": [*task["start_xy"], yaw, 0., 0.], "lateral_m_s": 0.,
             "steering": {"position": [0., 0.], "velocity": [0., 0.]},
             "controller_memory": {"last_ctrl": [0.]*4, "integral": 0.}}
        proof = gate.prove(p, .08, 0.)
        assert proof["accepted"]
        result[key] = proof
    (OUT / "PREFLIGHT.json").write_text(json.dumps({
        "passed": True, "new_phys_steps": 0, "roots": result,
    }, indent=2) + "\n")


def main():
    assert os.sched_getaffinity(0) == {2}
    tasks = paired.read(OUT / "TASKS.json")["tasks"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("preflight", "drive", "audit"))
    parser.add_argument("task", choices=tasks)
    parser.add_argument("method", choices=METHODS)
    args = parser.parse_args()
    task = tasks[args.task]
    assert not task["dynamic"] and task["normal_native_cap"] == 24000
    assert task["stop_native"] == 2200 and task["pose_stop_radius_m"] == .34
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        bank.OUT = fixed.OUT = entry.OUT = OUT
        entry.KEY = args.task
        guard.BrakeGate = entry.BrakeGate = fixed.ProductionGate
        guard.origin = fixed.live_origin
        if args.stage == "preflight":
            preflight(tasks)
            return
        source = paired.read(OUT / "SOURCE_READBACK.json")
        for name, expected in source["files"].items():
            assert drive.pilot.sha(ROOT / name) == expected, name
        if args.stage == "audit":
            bank.audit(args.method)
            return
        assert not (OUT / args.task / args.method).exists()
        drive.OUT = paired.OUT = paired.REFERENCE = OUT
        if args.method == "REFERENCE":
            drive.run(task, args.method, source["files"])
            return
        proof = paired.read(OUT / args.task / "PAIR_READBACK.json")
        for name, expected in proof["local_inputs"].items():
            assert drive.pilot.sha(ROOT / name) == expected, name
        build = drive.build_solver

        def guarded(method, task, vehicle, output, frozen):
            nominal = drive.Reference(task) if method == "RP-CCR-GUIDED" else build(method, task, vehicle, output, frozen)
            if method == "DWA":
                nominal = entry.global_run.RouteDWA(task, nominal)
            return bank.BankSolver(nominal, vehicle, output)

        drive.build_solver = guarded
        paired.run(task, args.method, source)


if __name__ == "__main__":
    main()
