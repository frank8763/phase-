"""Supervise the bounded, isolated saved audit."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2858_confirmation_g2_entry import launch as entry

if __name__ == "__main__":
    entry.OUT = ROOT / "runs" / HERE.name
    entry.HERE = HERE
    entry.UNIT = "phase-v2871-confirmation-g2-d202-mppi-saved-audit"
    raise SystemExit(entry.main())
