"""Use the exact native-memory audit for the new causal forecast and selected pulse."""
from pathlib import Path
import sys

import run


if __name__ == "__main__":
    scope = Path(sys.argv[1])
    independent = run.load("phase_v2390_reconstruction", run.modules / "v2382_shifted_crossing_pairs/audit.py")
    independent.run = run
    run.online.branch.certificate = run.certificate
    result = independent.audit(scope)
    run.online.branch.write(scope / "TRAJECTORY_AUDIT.json", result)
    assert result["passed"]
