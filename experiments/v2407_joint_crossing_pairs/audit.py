"""Reproduce each candidate from independent captured commands and sensor data."""
from pathlib import Path
import sys

import run


if __name__ == "__main__":
    scope = Path(sys.argv[1])
    arm = scope.parent.name
    run.Gate = run.dense.Gate if arm == "DENSE" else run.original_gate
    run.online.branch.PULSE = run.dense.PULSES[0] if arm == "DENSE" else 2100
    # Install the same certificate before the original audit wraps it to
    # measure coverage. Leave that wrapper in place during execution.
    run.online.branch.certificate = run.dense.certificate if arm == "DENSE" else run.broad_certificate

    def audited_execute(vehicle, gate, output, task, method):
        if method == "DENSE":
            gate.task = task
        return run.original_execute(vehicle, gate, output, task, "LONG")

    run.execute = audited_execute
    independent = run.load("phase_v2407_reconstruction", run.EXP / "v2382_shifted_crossing_pairs/audit.py")
    independent.run = run
    result = independent.audit(scope)
    run.online.branch.write(scope / "TRAJECTORY_AUDIT.json", result)
    assert result["passed"]
