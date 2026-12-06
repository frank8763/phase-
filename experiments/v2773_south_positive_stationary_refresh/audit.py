"""Run the original independent auditor without polluting its module bindings."""
from pathlib import Path
import sys

from dispatch import ANCHOR, EXP, load


if __name__ == "__main__":
    recovery = load(Path(__file__).with_name("run.py"), "phase_v2773_south_refresh_binding")
    bound = recovery.original()
    previous = sys.modules.get("run")
    try:
        sys.modules["run"] = bound
        auditor = load(EXP / "v2761_north_positive_causal_refresh/audit.py", "phase_v2773_independent_stationary_audit")
    finally:
        if previous is None:
            sys.modules.pop("run", None)
        else:
            sys.modules["run"] = previous
    auditor.ANCHOR, auditor.PRIOR_SCREEN = ANCHOR, bound.PRIOR_SCREEN
    auditor.write_audit(Path(sys.argv[1]))
