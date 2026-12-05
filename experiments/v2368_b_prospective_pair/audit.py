"""Run the existing independent causal audits with the B task binding."""
from pathlib import Path
import sys


def check_short(scope, run):
    short = run.load("phase_v2368_short_audit", run.ROOT / "experiments/v2332_dynamic_alternate_phase/audit.py")
    short.original.AdaptiveGate = short.GATES["RP-CCR-AXIS"]
    return {**short.original.audit(scope), "long_triggered": False}


def check_long(scope, run):
    frozen = run.load("phase_v2368_frozen_audit", run.ROOT / "experiments/v2357_crossing_a_paired_commitment/audit.py")
    return frozen.long_audit(scope, run)


if __name__ == "__main__":
    import run

    assert len(sys.argv) == 2
    scope = Path(sys.argv[1])
    report = check_long(scope, run) if (scope / "LONG_CERTIFICATE.json").is_file() else check_short(scope, run)
    run.online.branch.write(scope / "TRAJECTORY_AUDIT.json", report)
    assert report["passed"]
