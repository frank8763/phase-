"""Use the fixed bank at a preregistered four-centimeter entrance offset."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2328_global_static_entry_clearance"
KEY = "west_east_full"
spec = importlib.util.spec_from_file_location(
    "phase_v2327_bank", ROOT / "experiments/v2327_global_static_curvature_bank/run_bank.py")
bank = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bank)
fixed, entry, guard = bank.fixed, bank.entry, bank.guard
paired, drive = entry.paired, entry.drive
METHODS = ("REFERENCE", *entry.METHODS)


def main():
    assert os.sched_getaffinity(0) == {2}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("preflight", "drive", "audit"))
    parser.add_argument("method", choices=METHODS)
    args = parser.parse_args()
    task = paired.read(OUT / "TASKS.json")["tasks"][KEY]
    assert not task["dynamic"] and task["entry_y_offset_m"] == .04 and task["goal_xy"] == [4., -2.]
    assert task["normal_native_cap"] == 24000 and task["stop_native"] == 2200
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        bank.OUT = fixed.OUT = entry.OUT = OUT
        entry.BrakeGate = guard.BrakeGate = fixed.ProductionGate
        guard.origin = fixed.live_origin
        if args.stage == "preflight":
            setup = fixed.read(fixed.TESTS / "SETUP.json")
            p = {"body": [*task["start_xy"], 0., 0., 0.], "lateral_m_s": 0.,
                 "steering": {"position": [0., 0.], "velocity": [0., 0.]},
                 "controller_memory": {"last_ctrl": [0.]*4, "integral": 0.}}
            gate = fixed.ProductionGate(setup)
            proof = gate.prove(p, .08, .0298)
            assert proof["accepted"]
            (OUT / "ENTRY_QUALIFICATION.json").write_text(json.dumps({
                "passed": True, "physical_steps": 0, "hypothetical_initial_conservative": proof,
            }, indent=2) + "\n")
            return
        source = paired.read(OUT / "SOURCE_READBACK.json")
        for name, expected in source["files"].items():
            assert drive.pilot.sha(ROOT / name) == expected, name
        if args.stage == "audit":
            bank.audit(args.method)
            return
        assert not (OUT / KEY / args.method).exists()
        drive.OUT = paired.OUT = paired.REFERENCE = OUT
        if args.method == "REFERENCE":
            drive.run(task, args.method, source["files"])
            return
        reference = paired.read(OUT / KEY / "PAIR_READBACK.json")
        for name, expected in reference["local_inputs"].items():
            assert drive.pilot.sha(ROOT / name) == expected, name
        build = drive.build_solver

        def build_guarded(method, task, vehicle, output, source):
            nominal = drive.Reference(task) if method == "RP-CCR-GUIDED" else build(method, task, vehicle, output, source)
            if method == "DWA":
                nominal = entry.global_run.RouteDWA(task, nominal)
            return bank.BankSolver(nominal, vehicle, output)

        drive.build_solver = build_guarded
        paired.run(task, args.method, source)


if __name__ == "__main__":
    main()
