"""Bind the next fixed D101 MPPI development arm."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2889_confirmation_g3_development_entry import check as arm

if __name__ == "__main__":
    arm.OUT = ROOT / "runs" / HERE.name
    arm.ASSIGNMENT = "D101_static__MPPI"
    arm.main()
