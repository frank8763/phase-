"""Claim the first frozen D101 dynamic G2 capability."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2858_confirmation_g2_entry import launch as entry

if __name__ == "__main__":
    entry.OUT = ROOT / "runs" / HERE.name
    entry.HERE = HERE
    entry.UNIT = "phase-v2872-confirmation-g2-d101-dynamic-rpccr"
    raise SystemExit(entry.main())
