"""Bind V2878 to the frozen paired dynamic capability driver."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from experiments.v2873_confirmation_g2_dynamic_methods.capture import main

if __name__ == "__main__":
    main(HERE, "D301", "RP-CCR-AXIS")
