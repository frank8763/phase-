"""Run the established production profile on the second static fixture."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe")]
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2866_confirmation_g2_d202_dwa import check as static


if __name__ == "__main__":
    if sys.argv[1:] == ["worker"]:
        entry.work()
    else:
        static.METHOD = "V2852-D202-static-RP-CCR"
        static.WORKER = HERE / "check.py"
        static.AUDIT = ROOT / "experiments/v2868_confirmation_g2_d202_rpp/audit.py"
        entry.OUT = OUT
        entry.capture = static.capture
        entry.main()
