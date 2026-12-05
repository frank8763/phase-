"""Check all causal spans and each arm's archived pre-intervention trace."""
from pathlib import Path
import sys

import run


def main(scope):
    arm = scope.parents[2].name
    run.scoped(arm)
    auditor = run.load(run.EXP / "v2421_a_active_view_capture/audit.py")
    auditor.run = run
    auditor.main(scope)
    verdict = run.ref.read(scope / "TRAJECTORY_AUDIT.json")
    assert verdict["passed"]
    source = run.PARENT / arm / run.CASE / "PEEK/drive"
    equality = run.load(run.EXP / "v2372_b_allocator_exact_audit/audit.py")
    trigger = run.DECISION if verdict["end_reason"] == "CERTIFIED_A_NAVIGATION" else None
    result = equality.compare_traces(source, scope, run.ref.read, trigger)
    assert result["same_measured_prefix_native"] >= run.DECISION
    run.dense.online.branch.write(scope / "PREFIX_AUDIT.json", result)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
