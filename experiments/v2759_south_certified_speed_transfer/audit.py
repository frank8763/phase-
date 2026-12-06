"""Replay both the native selection and the additional certified alternative."""
from pathlib import Path
import sys

from dispatch import EXP, load


if __name__ == "__main__":
    verifier = load(EXP / "v2719_north_mid_commitment/audit.py", "phase_v2759_bound_pair_audit")
    verifier.audit(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
