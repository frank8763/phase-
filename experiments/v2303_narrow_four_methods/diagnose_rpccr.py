"""Evaluate the registered RP-CCR root gate on the two frozen static starts."""
import ctypes
import hashlib
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2303_narrow_four_methods"


def read(path):
    return json.loads(path.read_text())


def main():
    assert os.sched_getaffinity(0) == {4}
    planner = read(ROOT / "runs/v2296_rpccr_pose_goal/REGRESSION.json")
    binary = ROOT / planner["binary_path"]
    assert hashlib.sha256(binary.read_bytes()).hexdigest() == planner["binary_sha256"]
    library = ctypes.CDLL(str(binary))
    array = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
    library.static_pose.argtypes = [ctypes.c_double] * 3 + [array, ctypes.c_int, array, ctypes.c_int]
    library.static_pose.restype = ctypes.c_double
    rejection = read(OUT / "east_of_horizontal_partition_short/RP-CCR/drive/profile/RPCCR_LIVE_PROFILE_REJECTION.json")
    assert rejection["expanded"] == rejection["generated"] == rejection["rejected"] == 0
    assert rejection["status"] == "ANALYTICAL_SEARCH_CAP"
    floor = rejection["required_raw_m"]
    records = {}
    for name, task in read(OUT / "TASKS.json")["tasks"].items():
        terminal = OUT / name / "RP-CCR/drive"
        result = read(terminal / "RESULT.json")
        setup = read(terminal / "vehicle/SETUP.json")
        assert read(terminal / "PAIR_AUDIT.json")["passed"] and not setup["dynamic"]
        rect = np.asarray(setup["known"]["known_rectangles"], dtype=np.float64)
        circles = np.asarray(setup["known"]["known_circles"], dtype=np.float64)
        zero = np.empty(0, dtype=np.float64)
        start = [*task["start_xy"], task["start_yaw"]]
        initial = library.static_pose(*start, rect, len(rect), circles, len(circles))
        near_rect = min((library.static_pose(*start, p, 1, zero, 0), i)
                        for i, p in enumerate(rect))
        near_circle = min((library.static_pose(*start, zero, 0, p, 1), i)
                          for i, p in enumerate(circles))
        records[name] = {
            "body_start": start, "fixed_envelope_clearance_m": initial,
            "closest_rectangle": rect[near_rect[1]].tolist(),
            "closest_rectangle_clearance_m": near_rect[0],
            "closest_circle": circles[near_circle[1]].tolist(),
            "closest_circle_clearance_m": near_circle[0],
            "passes_original_root_floor": initial >= floor,
            "actual_minimum_clearance_m": result["minimum_actual_clearance_m"],
            "normal_native": result["normal_native"], "termination": result["termination"],
        }
    assert records["north_of_vertical_partition"]["passes_original_root_floor"]
    east = records["east_of_horizontal_partition_short"]
    assert not east["passes_original_root_floor"] and east["normal_native"] == 0
    evidence = {
        "physical_steps": 0, "original_planner_clearance_floor_m": floor,
        "existing_planner_binary": planner["binary_path"], "existing_planner_binary_sha256": planner["binary_sha256"],
        "actual_cause": "STATIC_ROOT_BELOW_ORIGINAL_PREDICTED_CLEARANCE_BEFORE_SEARCH",
        "lookup_status_preserved": rejection["status"], "expanded": rejection["expanded"],
        "results": records,
    }
    with (OUT / "RPCCR_EAST_ROOT_AUDIT.json").open("x") as stream:
        json.dump(evidence, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(evidence, ensure_ascii=False))


if __name__ == "__main__":
    main()
