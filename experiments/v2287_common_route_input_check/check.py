"""Compare the frozen RPP and MPPI observation frontends on real paired inputs."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2287_common_route_input_check"
BASE = ROOT / "runs/v2283_rpp_parameter_binding/drive"
PILOT = ROOT / "runs/v2282_paired_long_horizon/route_repair_common_02"
FRONTEND = {
    "RPP": ROOT / "experiments/v1966_rpp_current_interface/current_map.py",
    "MPPI": ROOT / "experiments/v2032_mppi_first_common_parallel/current_map.py",
}
KEYS = ("cells", "raw_cells", "rear_pose_speed", "footprint_xy",
        "origin", "resolution", "width", "height", "scan_marked_cells")


def load(name):
    spec = importlib.util.spec_from_file_location(f"paired_{name.lower()}", FRONTEND[name])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Frontend(np, public_sha256=module.sha(module.PUBLIC),
                           parameter_sha256=module.sha(module.PARAMS))


def main():
    assert os.sched_getaffinity(0) == {4}
    route = json.loads((PILOT / "PUBLIC_ROUTE.json").read_text())["path"]
    modules = {name: load(name) for name in FRONTEND}
    rows = []
    with (BASE / "REPLIES.jsonl").open() as stream:
        for line in stream:
            saved = json.loads(line)
            tick = saved["native_tick"]
            request = {
                "schema": "PHASE_CURRENT_SOLVER_INPUT_V1", "run_id": "common-route-input-check",
                "native_tick": tick, "sim_time": saved["scan"]["time"], "body": saved["body"],
                "scan": saved["scan"], "steering": [], "controller_memory": {},
                "goal_xy": [4.0, 0.0], "public_route": [row[:2] for row in route],
                "measurement_source_packet_sha256": saved["receipt_sha256"],
                "motion_class_prior_only": True, "physical_authority": False,
            }
            rpp = modules["RPP"].build(dict(request, method="RPP"))
            mppi = modules["MPPI"].build(dict(request, method="MPPI"))
            actual = hashlib.sha256(bytes(rpp["cells"])).hexdigest()
            assert actual == saved["costmap_sha256"] and rpp["rear_pose_speed"] == saved["rear_pose"]
            rows.append({"native_tick": tick, "saved_costmap_sha256": actual,
                         "differences": [key for key in KEYS if rpp[key] != mppi[key]]})
    assert len(rows) == 48
    with (OUT / "RESULT.json").open("x") as stream:
        json.dump({"saved_frames": len(rows), "matching_frames": sum(not row["differences"] for row in rows),
                   "rows": rows, "solver_calls": 0, "physics_steps": 0, "formal_task": False},
                  stream, indent=2)


if __name__ == "__main__":
    main()
