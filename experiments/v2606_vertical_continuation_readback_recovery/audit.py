"""Invoke the original independent audit against the recovered scope."""
from pathlib import Path
import sys

from dispatch import PRIOR_CODE, bind_worker, load


if __name__ == "__main__":
    bind_worker(PRIOR_CODE)
    load(PRIOR_CODE / "audit.py", "phase_2606_frozen_audit").main(Path(sys.argv[1]), sys.argv[2])
