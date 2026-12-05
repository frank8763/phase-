"""Audit every physical span and compare against the exact earlier observations."""
from pathlib import Path
import sys

import run


def main(scope):
    arm = scope.parents[2].name
    run.scoped(arm)
    independent = run.load(run.EXP / "v2421_a_active_view_capture/audit.py")
    independent.run = run
    independent.main(scope)
    record = run.ref.read(scope / "TRAJECTORY_AUDIT.json")
    assert record["passed"]
    prior = run.PARENT / arm / run.CASE / "NAVIGATE/drive"
    equality = run.load(run.EXP / "v2372_b_allocator_exact_audit/audit.py")
    trigger = run.FINAL_TICK if record["end_reason"] == "CERTIFIED_A_NAVIGATION" else None
    proof = equality.compare_traces(prior, scope, run.ref.read, trigger)
    assert proof["same_measured_prefix_native"] >= run.FINAL_TICK
    run.dense.online.branch.write(scope / "PREFIX_AUDIT.json", proof)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
