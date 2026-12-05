"""Independently regenerate the recorded fixed-duration causal trajectory."""
from pathlib import Path
import sys

import run


if __name__ == "__main__":
    scope = Path(sys.argv[1])
    assert scope.parent.name == run.ARM
    run.online.branch.PULSE = run.PULSE
    run.online.branch.certificate = run.fixed.certificate
    independent = run.load("phase_v2435_causal_audit", run.EXP / "v2382_shifted_crossing_pairs/audit.py")
    independent.run = run
    result = independent.audit(scope)
    run.write(scope / "TRAJECTORY_AUDIT.json", result)
    assert result["passed"]
