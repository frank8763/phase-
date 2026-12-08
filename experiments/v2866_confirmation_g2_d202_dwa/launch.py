"""Own one bounded curved-static DWA qualification service."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2858_confirmation_g2_entry import launch as entry

if __name__ == "__main__":
    entry.HERE = HERE
    entry.OUT = ROOT / "runs" / HERE.name
    entry.UNIT = "phase-v2866-confirmation-g2-d202-dwa"
    raise SystemExit(entry.main())
