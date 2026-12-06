"""Reuse the independent complete-stop and sensor audit on the bound layout."""
from pathlib import Path
import sys

from dispatch import EXP, load


if __name__ == "__main__":
    audit = load(EXP / "v2732_east_dynamic_stationary_reference/audit.py", "phase_v2739_bound_stationary_audit")
    audit.audit(Path(sys.argv[1]), sys.argv[2])
