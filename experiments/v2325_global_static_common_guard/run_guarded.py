"""Run and audit a public-route controller under one shared brake gate."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import sys

import numpy as np

from guard import BrakeGate, GuardedSolver

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2325_global_static_common_guard"
PARENT = ROOT / "runs/v2323_global_static_pair"
KEY = "west_east_full"
METHODS = ("RP-CCR-GUIDED", "RPP", "DWA", "MPPI")
spec = importlib.util.spec_from_file_location("phase_global_entry", ROOT / "experiments/v2323_global_static_pair/run.py")
global_run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(global_run)
paired, drive = global_run.paired, global_run.drive


def diagnose_initial():
    baseline = PARENT / KEY / "RP-CCR/drive"
    packet = paired.read(baseline / "profile/RPCCR_LIVE_INPUTS.json")[0]
    packet.update(sim_time=0., body_measured_at=0., sent_at=0., dynamic_discovered=False)
    gate = BrakeGate(paired.read(baseline / "vehicle/SETUP.json"))
    result = gate.prove(packet, .08, 0.)
    assert result["accepted"]
    print(json.dumps({"passed": True, "physical_steps": 0, "initial_certificate": result}))


def audit(method):
    scope = OUT / KEY / method / "drive"
    result = paired.read(scope / "RESULT.json")
    gate = BrakeGate(paired.read(scope / "vehicle/SETUP.json"))
    guards = [json.loads(line) for line in (scope / "COMMON_GUARD.jsonl").read_text().splitlines()]
    journal = [json.loads(line) for line in (scope / "DECISIONS.jsonl").read_text().splitlines()]
    commands = paired.read(scope / "vehicle/BODY_COMMANDS.json")
    admitted, reduced, refusals = 0, 0, 0
    with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        for row in guards:
            packet = row["origin"]
            tick = packet["native_tick"]
            entry = journal[tick//5]
            assert entry["native_tick"] == tick and entry["body"] == packet["body"]
            if tick:
                assert np.array_equal(packet["body"][:2], trace["qpos"][tick-1, :2])
                assert np.array_equal(packet["steering"]["position"], trace["qpos"][tick-1, [7, 9]])
            replay = [gate.prove(packet, *proof["request"]) for proof in row["checks"]]
            assert replay == row["checks"]
            choice = next((i for i, row in enumerate(replay) if row["accepted"]), None)
            assert row["accepted"] == (choice is not None)
            if choice is None:
                assert entry["kind"] == "TERMINAL_REFUSAL" and tick == result["normal_native"]
                refusals += 1
            else:
                assert entry["kind"] == "APPLY" and entry["command"] == replay[choice]["request"]
                assert all(row[1:3] == entry["command"] for row in commands[tick:tick+5])
                admitted += 1
                reduced += choice == 1
        assert admitted == sum(row["kind"] == "APPLY" for row in journal)
        assert all(row[1:3] == [0., 0.] for row in commands[result["normal_native"]:])
        cross = np.flatnonzero(trace["qpos"][:, 0] >= 0)
        x_max = float(trace["qpos"][:, 0].max())
    report = {"passed": True, "method": method, "independent_process": True,
              "admitted_five_step_controls": admitted, "reduced_speed_controls": reduced,
              "guard_refusals": refusals, "validated_predictions": sum(len(row["checks"]) for row in guards),
              "first_cross_x0_native": int(cross[0] + 1) if len(cross) else None, "max_x_m": x_max}
    (scope / "COMMON_GUARD_AUDIT.json").write_text(json.dumps(report, indent=2) + "\n")


def main():
    assert os.sched_getaffinity(0) == {2}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("preflight", "drive", "audit"))
    parser.add_argument("method", choices=METHODS)
    args = parser.parse_args()
    task = paired.read(OUT / "TASKS.json")["tasks"][KEY]
    assert not task["dynamic"] and task["start_goal_distance_m"] == 8.
    assert task["normal_native_cap"] == 24000 and task["stop_native"] == 2200
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.stage == "preflight":
            diagnose_initial()
            return
        source = paired.read(OUT / "SOURCE_READBACK.json")
        for name, expected in source["files"].items():
            assert drive.pilot.sha(ROOT / name) == expected, name
        if args.stage == "audit":
            audit(args.method)
            return
        proof = paired.read(PARENT / KEY / "PAIR_READBACK.json")
        for name, expected in proof["local_inputs"].items():
            assert drive.pilot.sha(ROOT / name) == expected, name
        drive.OUT = paired.OUT = OUT
        paired.REFERENCE = PARENT
        build = drive.build_solver

        def build_guarded(method, task, vehicle, output, source):
            nominal = drive.Reference(task) if method == "RP-CCR-GUIDED" else build(method, task, vehicle, output, source)
            if method == "DWA":
                nominal = global_run.RouteDWA(task, nominal)
            return GuardedSolver(nominal, vehicle, output)

        drive.build_solver = build_guarded
        paired.run(task, args.method, source)


if __name__ == "__main__":
    main()
