"""Seed and query the original native MPPI engine for the registered dynamic fixtures."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2862_confirmation_g2_d101_mppi import native

if __name__ == "__main__":
    native.CORE = Path("/opt/ros/jazzy/lib/libmppi_controller.so")
    assert native.CORE.read_bytes() == (
        ROOT / "runs/v856_nav2_foundation/rootfs/opt/ros/jazzy/lib/libmppi_controller.so"
    ).read_bytes()
    request = json.load(sys.stdin)
    layout = request["seed"]["layout_id"]
    assert layout in ("D101", "D301")
    seed = native.seed_row(layout)
    assert request["seed"] == seed
    native.seed_row = lambda _: seed
    print("PHASE_MPPI_RESULT " + json.dumps(native.call(request), allow_nan=False))
