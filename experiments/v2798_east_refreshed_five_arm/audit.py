"""Run the frozen independent causal audit on the east matched prefix."""
from pathlib import Path
import sys

from dispatch import EXP, load


if __name__ == "__main__":
    verifier = load(EXP / "v2719_north_mid_commitment/audit.py", "east_refreshed_independent_causal")
    verifier.audit(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
