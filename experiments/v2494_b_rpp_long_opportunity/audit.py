"""Reconstruct the RPP request, both gates and physical reserve from the recorded root."""
from pathlib import Path
import sys

import run
from dispatch import load


if __name__ == "__main__":
    scope = Path(sys.argv[1])
    comparator = load(run.EXP / "v2485_b_opposite_native_feedback/audit.py")
    result = comparator.audit(scope, scope)
    run.online.branch.write(scope / "TRAJECTORY_AUDIT.json", result)
    assert result["passed"]
