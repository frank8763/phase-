"""Use the V2858 compiled-scene verifier with the corrected input template."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2858_confirmation_g2_entry import check as entry

if __name__ == "__main__":
    entry.OUT = ROOT / "runs" / HERE.name
    entry.ASSEMBLY = entry.OUT / "REGISTERED_TEMPLATE.xml"
    entry.main()
