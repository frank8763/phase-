"""Reuse the independent moving-reference audit with the east binding."""
from pathlib import Path
import sys

from dispatch import EXP, load


if __name__ == "__main__":
    verifier = load(EXP / "v2710_north_dynamic_moving_reference/audit.py", "phase_v2733_moving_audit")
    verifier.audit(Path(sys.argv[1]), sys.argv[2])
