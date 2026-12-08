"""Reuse the paired RPP method on the fixed D202 curved path."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe")]
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2861_confirmation_g2_d101_rpp import check as rpp
from experiments.v2866_confirmation_g2_d202_dwa import check as static


if __name__ == "__main__":
    if sys.argv[1:] == ["worker"]:
        rpp.OUT = OUT
        rpp.work()
    else:
        static.METHOD = "V2852-D202-static-RPP"
        static.WORKER = HERE / "check.py"
        static.AUDIT = HERE / "audit.py"
        entry.OUT = OUT
        entry.capture = static.capture
        entry.main()
