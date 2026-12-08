"""Run the proved MPPI peer with the frozen D202 layout seed."""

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
    registered = native.seed_row("D202")
    request = json.load(sys.stdin)
    assert request["seed"] == registered
    # The previous wrapper pinned its local fixture id. The native
    # engine seeding routine independently re-derives the supplied id.
    native.seed_row = lambda _: registered
    result = native.call(request)
    print("PHASE_MPPI_RESULT " + json.dumps(result, allow_nan=False))
