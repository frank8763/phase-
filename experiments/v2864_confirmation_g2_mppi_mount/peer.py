"""Bind the exact canonical library pathname expected by the original RNG helper."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2862_confirmation_g2_d101_mppi import native

if __name__ == "__main__":
    import json

    native.CORE = Path("/opt/ros/jazzy/lib/libmppi_controller.so")
    assert native.CORE.read_bytes() == (
        ROOT / "runs/v856_nav2_foundation/rootfs/opt/ros/jazzy/lib/libmppi_controller.so"
    ).read_bytes()
    result = native.call(json.load(sys.stdin))
    print("PHASE_MPPI_RESULT " + json.dumps(result, allow_nan=False))
