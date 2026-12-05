"""Select the original short audit or the exact native-memory long audit."""
from pathlib import Path
import sys

from run import entry


if __name__ == "__main__":
    scope = Path(sys.argv[1])
    pair = entry.paired(scope.parents[2].name)
    if (scope / "LONG_CERTIFICATE.json").is_file():
        audit = entry.load("phase_v2373_exact", entry.MODULES / "v2372_b_allocator_exact_audit/audit.py")
        report = audit.check_long(scope, pair)
    else:
        audit = entry.load("phase_v2373_short", entry.MODULES / "v2368_b_prospective_pair/audit.py")
        report = audit.check_short(scope, pair)
    pair.online.branch.write(scope / "TRAJECTORY_AUDIT.json", report)
    assert report["passed"]
