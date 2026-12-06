"""Run the original independent replay and causal checks from the fixed west root."""
from pathlib import Path
import sys

from dispatch import EXP, load


if __name__ == "__main__":
    verifier = load(EXP / "v2719_north_mid_commitment/audit.py", "phase_v2781_mppi_independent_audit")
    verifier.audit(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
