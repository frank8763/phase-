"""Use the existing independent coverage and verify the exact earlier prefix."""
from pathlib import Path
import sys

import run


def main(scope):
    arm = scope.parents[2].name
    run.scoped(arm)
    audit = run.load(run.EXP / "v2421_a_active_view_capture/audit.py")
    audit.run = run
    audit.main(scope)
    source = (run.RUNS/"v2421_a_active_view_capture"/run.CASE/"PEEK/drive"
              if arm=="active" else run.REFERENCE/run.CASE/"REFERENCE/drive")
    count = run.ref.read(scope/"TRAJECTORY_AUDIT.json")
    if count["end_reason"] == "LATE_OBSERVATION_COMPLETED":
        equality = run.load(run.EXP / "v2372_b_allocator_exact_audit/audit.py")
        result = equality.compare_traces(source,scope,run.ref.read,run.TRIGGER)
        run.dense.online.branch.write(scope/"PREFIX_AUDIT.json",result)


if __name__=="__main__":
    main(Path(sys.argv[1]))
