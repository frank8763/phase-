"""Regression check for the V2281 RP-CCR finite-progress wall-cap fix."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rpccr_planner  # noqa: E402


def main() -> None:
    setup = json.loads(
        (ROOT / "runs/v2281_strong_common_comparison/formal/RP-CCR/common_09_retry_09/vehicle/SETUP.json").read_text()
    )
    packet = {
        "native_tick": 0,
        "sim_time": 0.0,
        "body": [4.0, -1.9, 3.141592653589793, 0.0, 0.0],
        "steering": {"position": [0.0, 0.0], "velocity": [0.0, 0.0]},
        "controller_memory": {"last_ctrl": [0.0, 0.0, 0.0, 0.0], "integral": 0.0},
    }
    result = rpccr_planner.construct(
        setup,
        packet,
        None,
        [-4.0, -2.0],
        wall_s=2.0,
        max_expansions=20000,
    )
    assert result["passed"] is True
    assert result["status"] == "ORIGINAL_PYTHON_FINITE_PROGRESS_SOURCE_NOT_ARRIVAL"
    assert result["functional_goal_source"] is False
    assert result["minimum_raw_m"] >= 0.24353421020226934
    print(json.dumps({key: result[key] for key in ("status", "expanded", "minimum_raw_m")}))


if __name__ == "__main__":
    main()
