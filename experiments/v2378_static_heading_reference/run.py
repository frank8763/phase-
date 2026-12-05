"""Run and independently audit one bounded, guarded reverse tracking change."""
import fcntl
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2378_static_heading_reference"
PARENT = ROOT / "runs/v2330_static_terminal_alignment"
KEY = "east_west_aligned"
PREVIOUS = PARENT / KEY / "REFERENCE/drive"
SCOPE = OUT / KEY / "REFERENCE/drive"
LOOKAHEAD = .45
spec = importlib.util.spec_from_file_location("phase_v2378_existing_alignment", ROOT / "experiments/v2330_static_terminal_alignment/run_aligned.py")
legacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)
drive, bank, fixed = legacy.drive, legacy.bank, legacy.fixed
read = fixed.read


class HeadingReference(drive.Reference):
    def solve(self, vehicle, goal):
        speed, yaw_rate, packet = super().solve(vehicle, goal)
        x, _, yaw, _, _ = vehicle.body()
        heading_error = math.remainder(float(self.path[self.cursor, 2])-yaw, math.tau)
        weight = min(1., max(0., (3*LOOKAHEAD-(x-goal[0]))/LOOKAHEAD))
        corrected = yaw_rate+weight*speed*heading_error/LOOKAHEAD
        return speed, max(-speed/1.32, min(speed/1.32, corrected)), packet


def make_vehicle(body):
    return SimpleNamespace(body=lambda: body, scan=lambda: {})


def preflight(task):
    with (PREVIOUS / "DECISIONS.jsonl").open() as stream:
        witness = json.loads(stream.readline())
    assert witness["native_tick"] == 0 and witness["kind"] == "APPLY"
    assert witness["body"][:3] == [*task["start_xy"], task["start_yaw"]]
    rule = HeadingReference(task)
    speed, turn, _ = rule.solve(make_vehicle(witness["body"]), task["goal_xy"])
    assert [speed, turn] == witness["command"]
    setup = read(PREVIOUS / "vehicle/SETUP.json")
    origin = {"body": witness["body"], "lateral_m_s": 0., "steering": {"position": [0., 0.], "velocity": [0., 0.]},
              "controller_memory": {"last_ctrl": [0.]*4, "integral": 0.}}
    gate = fixed.ProductionGate(setup)
    proposed = [gate.prove(origin, *action) for action in bank.options(speed, turn)]
    witness = {"passed": any(item["accepted"] for item in proposed), "trials": proposed,
               "actual_reference_model_sha256": setup["model_sha256"], "new_physical_steps": 0}
    drive.pilot.write(OUT / "PREFLIGHT.json", witness)
    assert witness["passed"]


def audit(task):
    bank.audit("REFERENCE")
    decisions = [json.loads(line) for line in (SCOPE / "COMMON_GUARD.jsonl").read_text().splitlines()]
    policy = HeadingReference(task)
    for row in decisions:
        request = policy.solve(make_vehicle(row["origin"]["body"]), task["goal_xy"])[:2]
        assert tuple(row["checks"][0]["request"]) == request
    envelope = legacy.load("phase_v2378_static_footprint", ROOT / "experiments/v2330_static_terminal_alignment/static_envelope_readout.py")
    terminal = read(SCOPE / "RESULT.json")
    geometry = envelope.readout(SCOPE, terminal)
    assert all(read(SCOPE / f"{name}.json")["passed"] for name in ("REPLAY", "TRACE_AUDIT", "INDEPENDENT_AUDIT",
                                                                  "COMMON_GUARD_AUDIT", "CURVATURE_BANK_AUDIT"))
    drive.pilot.write(SCOPE / "HEADING_AUDIT.json", {"passed": True, "nominal_policy_requests_reconstructed": len(decisions),
                      "fixed_footprint_readout": geometry, "no_formal_additions": True})


def main():
    assert os.sched_getaffinity(0) == {2}
    condition, stage = sys.argv[1:]
    assert condition == "reverse" and stage in {"preflight", "drive", "audit"}
    bank.OUT = fixed.OUT = legacy.entry.OUT = drive.OUT = OUT
    legacy.entry.KEY = KEY
    legacy.guard.BrakeGate = legacy.entry.BrakeGate = fixed.ProductionGate
    legacy.guard.origin = fixed.live_origin
    proof = read(OUT / "SOURCE_READBACK.json")
    assert all(drive.pilot.sha(ROOT / name) == digest for name, digest in proof["files"].items())
    archived = read(OUT / "ARCHIVED_INITIAL_INPUTS.json")
    assert all(drive.pilot.sha(ROOT / name) == digest for name, digest in archived.items())
    task = read(OUT / "TASKS.json")["tasks"][KEY]
    assert task["stop_native"] == 2200 and task["pose_stop_radius_m"] == .34 and not task["dynamic"]
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if stage == "preflight":
            preflight(task)
        elif stage == "audit":
            audit(task)
        else:
            check = read(OUT / "PREFLIGHT_READBACK.json")
            assert all(drive.pilot.sha(ROOT / name) == digest for name, digest in check["files"].items())
            original_create = drive.create_vehicle

            def create(out, definition):
                vehicle = original_create(out, definition)
                setup = read(vehicle.out / "SETUP.json")
                assert setup["model_sha256"] == read(OUT / "PREFLIGHT.json")["actual_reference_model_sha256"]
                with np.load(PREVIOUS / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as original:
                    assert np.array_equal(vehicle.initial, original["state"])
                return vehicle

            drive.create_vehicle = create
            drive.build_solver = lambda method, definition, vehicle, out, source: bank.BankSolver(HeadingReference(definition), vehicle, out)
            drive.run(task, "REFERENCE", proof["files"])


if __name__ == "__main__":
    main()
