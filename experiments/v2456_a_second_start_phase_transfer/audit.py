"""Use the original causal reconstruction and verify the new shared reset."""
from pathlib import Path
import sys

from dispatch import EXP, load


if __name__ == "__main__":
    load(EXP / "v2454_a_causal_phase_seed_last_cell/audit.py").main(Path(sys.argv[1]))
