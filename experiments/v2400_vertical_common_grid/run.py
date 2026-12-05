"""Test the same larger safe fallback for four unchanged nominal methods."""
import fcntl
import importlib.util
import json
from pathlib import Path
import os
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2400_vertical_common_grid"
PRIOR = ROOT / "runs/v2396_vertical_static_dispatch"
DIAGNOSTIC = ROOT / "runs/v2398_vertical_refusal_diagnostic"
NORTH, SOUTH = "north_south_full_pose", "south_north_full_pose"
SPEEDS = (.01, .03, .05, .08, .1)
FRACTIONS = (-1., -.75, -.5, -.25, 0., .25, .5, .75, 1.)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


aligned = load("phase_v2400_aligned", ROOT / "experiments/v2330_static_terminal_alignment/run_aligned.py")
bank = aligned.bank
aligned.OUT = OUT


def grid(gate, packet):
    return [gate.prove(packet, speed, fraction*speed/1.32) for speed in SPEEDS for fraction in FRACTIONS]


def choose(cells, nominal_yaw):
    return max((cell for cell in cells if cell["accepted"]), default=None,
               key=lambda cell: (cell["request"][0], min(cell["motion_lower_m"], cell["stop_2200_lower_m"]),
                                 -abs(cell["request"][1] - nominal_yaw)))


class ExpandedBank(bank.BankSolver):
    def solve(self, vehicle, goal):
        speed, yaw, receipt = self.nominal.solve(vehicle, goal)
        packet = aligned.fixed.live_origin(vehicle, float(vehicle.d.time))
        checks = []
        winner = None
        cells = None
        for request in bank.options(speed, yaw):
            checks.append(self.gate.prove(packet, *request))
            if checks[-1]["accepted"]:
                winner = checks[-1]
                break
        if winner is None:
            cells = grid(self.gate, packet)
            winner = choose(cells, yaw)
            if winner is not None:
                checks.append(winner)
        with self.output.open("a") as stream:
            stream.write(json.dumps({"origin": packet, "checks": checks, "accepted": winner is not None,
                                     "fallback_grid": cells}, allow_nan=False) + "\n")
        if winner is None:
            raise RuntimeError("COMMON_STATIC_PREDICTION_AND_BRAKE_REFUSED")
        return *winner["request"], receipt


def audit(method):
    bank.old_audit(method)
    scope = OUT / aligned.entry.KEY / method / "drive"
    gate = aligned.fixed.ProductionGate(aligned.paired.read(scope / "vehicle/SETUP.json"))
    rows = [json.loads(line) for line in (scope / "COMMON_GUARD.jsonl").read_text().splitlines()]
    grid_queries = grid_admissions = 0
    first = None
    for row in rows:
        checks = row["checks"]
        initial = checks[0]["request"]
        expected = list(bank.options(*initial))
        if row["fallback_grid"] is None:
            assert row["accepted"] and checks[-1]["accepted"]
            assert [tuple(item["request"]) for item in checks] == expected[:len(checks)]
            continue
        assert [tuple(item["request"]) for item in checks[:len(expected)]] == expected
        assert not any(item["accepted"] for item in checks[:len(expected)])
        cells = grid(gate, row["origin"])
        assert cells == row["fallback_grid"]
        winner = choose(cells, initial[1])
        assert checks[len(expected):] == ([winner] if winner is not None else [])
        assert row["accepted"] == (winner is not None)
        grid_queries += 1
        if winner is not None:
            grid_admissions += 1
            if first is None:
                first = row["origin"]["native_tick"]
    (scope / "CURVATURE_BANK_AUDIT.json").write_text(json.dumps({
        "passed": True, "causal_requests": len(rows), "grid_queries": grid_queries,
        "grid_admissions": grid_admissions, "first_grid_admission_native": first,
    }, indent=2) + "\n")


def preflight():
    assert os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        proof = aligned.paired.read(OUT / "SOURCE_READBACK.json")
        assert all(aligned.drive.pilot.sha(ROOT / name) == sha for name, sha in proof["files"].items())
        aligned.fixed.OUT = OUT
        expected = aligned.paired.read(DIAGNOSTIC / "drive/RESULT.json")["rows"]
        entries = {}
        for method in ("RP-CCR-GUIDED", "RPP"):
            drive = PRIOR / NORTH / method / "drive"
            gate = aligned.fixed.ProductionGate(aligned.paired.read(drive / "vehicle/SETUP.json"))
            refusal = json.loads((drive / "COMMON_GUARD.jsonl").read_text().splitlines()[-1])
            assert not refusal["accepted"]
            assert [gate.prove(refusal["origin"], *item["request"]) for item in refusal["checks"]] == refusal["checks"]
            cells = grid(gate, refusal["origin"])
            expected_cells = expected[f"{method}/refusal"]["candidate"]["cells"]
            assert cells == expected_cells
            selected = choose(cells, refusal["checks"][0]["request"][1])
            assert selected is not None
            entries[method] = selected
        (OUT / "PREFLIGHT.json").write_text(json.dumps({
            "passed": True, "new_physical_steps": 0, "saved_refusal_roots": entries,
        }, indent=2) + "\n")


def main():
    label, operation = sys.argv[1:]
    task = label.replace("-", "_")
    if task == NORTH and operation == "preflight":
        preflight()
        return
    method, _, stage = operation.rpartition("-")
    assert task in {NORTH, SOUTH} and method in aligned.METHODS[1:] and stage in {"drive", "audit"}
    bank.BankSolver, bank.audit = ExpandedBank, audit
    sys.argv[1:] = [stage, task, method]
    aligned.main()


if __name__ == "__main__":
    main()
