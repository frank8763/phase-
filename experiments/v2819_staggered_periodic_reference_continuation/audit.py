"""Reconstruct the saved-root continuation in the existing independent auditor."""
from pathlib import Path
import sys

from dispatch import EXP, KEYS, load


if __name__ == "__main__":
    assert sys.argv[2] in KEYS
    verifier = load(EXP / "v2710_north_dynamic_moving_reference/audit.py", "phase_v2819_independent_moving_audit")
    verifier.reference.bind(sys.argv[2])
    verifier.audit(Path(sys.argv[1]), sys.argv[2])
