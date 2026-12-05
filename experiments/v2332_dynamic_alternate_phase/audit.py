"""Independent dynamic reconstruction at the preregistered alternate phase."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "experiments" / name) for name in (
    "v2317_crossing_reacquire", "v2315_adaptive_crossing", "v2331_dynamic_axis_ablation")]
from adaptive import load
from gates import GATES

original = load("v2332_independent_alt_phase", ROOT / "experiments/v2317_crossing_reacquire/audit.py")

if __name__ == "__main__":
    assert len(sys.argv) == 2
    scope = Path(sys.argv[1])
    original.AdaptiveGate = GATES[scope.parent.name]
    result = original.audit(scope)
    result["method_variant"] = scope.parent.name
    result["persistent_axis_interval"] = scope.parent.name == "RP-CCR-AXIS"
    with (scope / "TRAJECTORY_AUDIT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    assert result["passed"]
