"""Forward to the original independent stationary audit."""
from pathlib import Path
import sys

from dispatch import EXP, load


if __name__ == "__main__":
    verifier = load(EXP / "v2732_east_dynamic_stationary_reference/audit.py", "phase_v2742_bound_stationary_audit")
    verifier.audit(Path(sys.argv[1]), sys.argv[2])
