"""Bind the unused original D101 dynamic A RP-CCR-AXIS development slot."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2889_confirmation_g3_development_entry import check as arm
from experiments.v2897_confirmation_g3_d101_dynamic_first import check as dynamic

if __name__ == "__main__":
    arm.OUT = ROOT / "runs" / HERE.name
    arm.HERE = dynamic.HERE
    arm.ASSIGNMENT = "D101_dynamic_A__RP-CCR-AXIS"
    arm.MeasuredBackend = dynamic.MeasuredBackend
    arm.main()
