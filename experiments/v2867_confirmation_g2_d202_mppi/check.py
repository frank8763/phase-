"""Bind the reusable curved-static driver to the qualified seeded MPPI path."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe")]
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2862_confirmation_g2_d101_mppi import check as mppi
from experiments.v2864_confirmation_g2_mppi_mount import check as mount
from experiments.v2866_confirmation_g2_d202_dwa import check as static
from experiments.v2855_confirmation_offline_runtime_adapters.mppi_seed import seed_row


if __name__ == "__main__":
    if sys.argv[1:] == ["worker"]:
        mount.HERE = HERE
        mppi.GRID = OUT / "INPUTS/drive/PUBLIC_STATIC_GRID.json"
        mppi.seed_row = lambda _: seed_row("D202")
        mppi.native_query = mount.mounted_query
        mppi.work()
    else:
        static.METHOD = "V2852-D202-static-MPPI"
        static.WORKER = HERE / "check.py"
        static.AUDIT = HERE / "audit.py"
        entry.OUT = OUT
        entry.capture = static.capture
        entry.main()
