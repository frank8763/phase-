"""Own the single registered scene-binding qualification entry."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2858_confirmation_g2_entry import launch as entry

if __name__ == "__main__":
    entry.HERE = HERE
    entry.OUT = ROOT / "runs" / HERE.name
    entry.UNIT = "phase-v2859-confirmation-g2-scene-entry"
    raise SystemExit(entry.main())
