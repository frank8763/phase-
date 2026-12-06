"""Attach the east anchor to the frozen independent stationary audit."""
from pathlib import Path
import sys

from dispatch import EXP, HERE, load


def bind_auditor():
    worker = load(HERE / "run.py", "east_stationary_audit_fixture")
    original = sys.modules.get("run")
    try:
        sys.modules["run"] = worker
        return load(EXP / "v2761_north_positive_causal_refresh/audit.py", "east_independent_stationary_auditor")
    finally:
        if original is None:
            sys.modules.pop("run", None)
        else:
            sys.modules["run"] = original


if __name__ == "__main__":
    bind_auditor().write_audit(Path(sys.argv[1]))
