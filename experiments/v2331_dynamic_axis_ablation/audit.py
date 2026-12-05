"""Independently reproduce each selected axis-memory treatment."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/v2317_crossing_reacquire"))
from adaptive import load
from gates import GATES

prior = load("overnight_recovery_audit", ROOT / "experiments/v2317_crossing_reacquire/audit.py")


if __name__ == "__main__":
    scope = Path(sys.argv[1])
    method = scope.parent.name
    prior.AdaptiveGate = GATES[method]
    output = prior.audit(scope)
    output["method_variant"] = method
    output["persistent_axis_interval"] = method == "RP-CCR-AXIS"
    with (scope / "TRAJECTORY_AUDIT.json").open("x") as stream:
        json.dump(output, stream, indent=2, allow_nan=False)
        stream.write("\n")
    assert output["passed"]
