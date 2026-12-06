"""Bind each layout before reconstructing its causal and physical record."""
from pathlib import Path
import sys

from dispatch import EXP, load


if __name__ == "__main__":
    verifier = load(EXP / "v2710_north_dynamic_moving_reference/audit.py", "phase_v2744_moving_audit")
    verifier.reference.bind(sys.argv[2])
    verifier.audit(Path(sys.argv[1]), sys.argv[2])
