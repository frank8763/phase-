"""Check the prospective trigger against independently archived causal evidence."""
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OLD = ROOT / "runs/v2332_dynamic_alternate_phase/visible_crossing_B/RP-CCR-AXIS/drive"
BRANCH = ROOT / "runs/v2348_causal_parked_crossing_branch"
SCREEN = ROOT / "runs/v2349_causal_commitment_trigger/drive/RESULT.json"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rows(path):
    with path.open() as stream:
        return [json.loads(row) for row in stream]


def main(scope):
    branch = load("phase_v2351_independent_branch", ROOT / "experiments/v2346_crossing_certified_refuge_branch/run.py")
    trigger = scope / "LONG_CERTIFICATE.json"
    if not trigger.is_file():
        auditor = load("phase_v2351_independent_short", ROOT / "experiments/v2332_dynamic_alternate_phase/audit.py")
        auditor.original.AdaptiveGate = auditor.GATES["RP-CCR-AXIS"]
        result = auditor.original.audit(scope)
        branch.write(scope / "TRAJECTORY_AUDIT.json", {"long_triggered": False, **result})
        assert result["passed"]
        return

    certified = branch.read(trigger)
    prior = branch.read(SCREEN)["phases"]["three_pi_over_2"]
    assert certified["root_selected_by_causal_trigger"] and certified["recorded_before_action"] and certified["admitted"]
    assert certified["native_tick"] == prior["first_admitted_native"]
    attempts = rows(scope / "LONG_ATTEMPTS.jsonl")
    assert [row["native_tick"] for row in attempts] == [row["native_tick"] for row in prior["checks"]]
    for actual, expected in zip(attempts, prior["checks"], strict=True):
        expected = expected["checks"][0]
        decision = expected["forecast_variants"]["bounded_speed_acceleration"]
        assert abs(actual["actor_m"]-decision["dynamic_m"]) <= 1e-12
        assert actual["admitted"] == decision["qualified"]
        assert all(actual[key] == expected[key] for key in ("rollout_state_sha256", "rollout_ctrl_sha256"))

    prefix = [row for row in rows(OLD / "CAUSAL_DECISIONS.jsonl") if row["native_tick"] < certified["native_tick"]]
    assert prefix == rows(scope / "CAUSAL_DECISIONS.jsonl")
    branch.TICK, branch.PULSE = certified["native_tick"], certified["pulse_native"]
    branch.REFERENCE, branch.OUT, branch.DRIVE = OLD, BRANCH, scope
    branch.audit()
    branch_proof = branch.read(scope / "BRANCH_AUDIT.json")
    branch.write(scope / "TRAJECTORY_AUDIT.json", {"long_triggered": True,
        "causal_prefix_decisions_identical": True, "long_attempts_reconstructed": len(attempts), **branch_proof})


if __name__ == "__main__":
    assert len(sys.argv) == 2
    main(Path(sys.argv[1]))
