"""Offer a fixed smaller-curvature bank to the same complete brake gate."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2327_global_static_curvature_bank"
asset = ROOT / "experiments/v2326_global_static_bound_allocator/run_fixed.py"
spec = importlib.util.spec_from_file_location("phase_allocator_bound", asset)
fixed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixed)
guard, entry = fixed.guard, fixed.entry
old_audit = entry.audit


def options(v, w):
    choices = [(v, w)]
    if v > .03:
        choices.append((.03, w*(.03/v)))
    choices += [(v, w*.5), (v, w*.25), (v, 0.)]
    if v > .03:
        choices.append((.03, 0.))
    return tuple(dict.fromkeys(choices))


class BankSolver(guard.GuardedSolver):
    def solve(self, vehicle, goal):
        v, w, receipt = self.nominal.solve(vehicle, goal)
        packet = fixed.live_origin(vehicle, float(vehicle.d.time))
        trials = []
        for speed, yaw in options(v, w):
            trials.append(self.gate.prove(packet, speed, yaw))
            if trials[-1]["accepted"]:
                break
        accepted = trials[-1]["accepted"]
        with self.output.open("a") as stream:
            stream.write(json.dumps({"origin": packet, "checks": trials, "accepted": accepted},
                                    allow_nan=False) + "\n")
        if not accepted:
            raise RuntimeError("COMMON_STATIC_PREDICTION_AND_BRAKE_REFUSED")
        return *trials[-1]["request"], receipt


def preflight():
    fixed.preflight()
    base = ROOT / "runs/v2326_global_static_bound_allocator/west_east_full/RP-CCR-GUIDED/drive"
    refusal = json.loads((base / "COMMON_GUARD.jsonl").read_text().splitlines()[0])
    p = refusal["origin"]
    gate = fixed.ProductionGate(fixed.read(base / "vehicle/SETUP.json"))
    v, w = refusal["checks"][0]["request"]
    proofs = [gate.prove(p, *option) for option in options(v, w)]
    assert proofs[:2] == refusal["checks"]
    assert any(item["accepted"] and item["request"][0] > 0 for item in proofs[2:])
    (OUT / "BANK_QUALIFICATION.json").write_text(json.dumps({
        "passed": True, "physical_steps": 0, "initial_actual_input": p, "predictions": proofs,
    }, indent=2) + "\n")


def audit(method):
    old_audit(method)
    scope = OUT / entry.KEY / method / "drive"
    rows = [json.loads(line) for line in (scope / "COMMON_GUARD.jsonl").read_text().splitlines()]
    changed = 0
    escaped = 0
    for row in rows:
        choices = row["checks"]
        request = choices[0]["request"]
        expected = list(options(*request))
        assert [tuple(option["request"]) for option in choices] == expected[:len(choices)]
        if row["accepted"]:
            assert choices[-1]["accepted"] and not any(proof["accepted"] for proof in choices[:-1])
            changed += len(choices) > 1
            escaped += len(choices) > 2 and expected[0][0] > .03
    witness = {"passed": True, "descent_options_used": changed,
               "smaller_curvature_options_used": escaped, "causal_requests": len(rows)}
    (scope / "CURVATURE_BANK_AUDIT.json").write_text(json.dumps(witness, indent=2) + "\n")


if __name__ == "__main__":
    fixed.OUT = entry.OUT = OUT
    entry.BrakeGate = guard.BrakeGate = fixed.ProductionGate
    entry.GuardedSolver = BankSolver
    guard.origin = fixed.live_origin
    entry.diagnose_initial = preflight
    entry.audit = audit
    entry.main()
