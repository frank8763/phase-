"""Run the registered public-route geometry check on each held-out map."""
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
PLANNER = ROOT / "experiments/v2394_north_south_static_course/screen.py"


def main():
    assert os.sched_getaffinity(0) == {4}
    for path, expected in json.loads((OUT / "SOURCE_READBACK.json").read_bytes())["files"].items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == expected, path
    registration = json.loads((HERE / "REGISTRATION.json").read_bytes())
    baseline = json.loads((ROOT / registration["baseline_field"]).read_bytes())
    spec = importlib.util.spec_from_file_location("registered_forward_route_geometry", PLANNER)
    planner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(planner)
    planner.FLOOR = registration["geometric_route_design_floor_m"]
    data = []
    for rule in registration["cases"]:
        rects = [row.copy() for row in baseline["known_rectangles"]]
        for key, row in rule["replace_rectangles"].items():
            assert len(row) == 4 and min(row[2:]) > 0.
            rects[int(key)] = row
        layout = {
            "layout_id": rule["id"],
            "known_rectangles": rects,
            "known_circles": baseline["known_circles"],
        }
        field = SimpleNamespace(half=np.array([.44, .375]), center_local=np.array([.30, 0.]),
                                rectangles=np.asarray(rects), circles=np.asarray(layout["known_circles"]),
                                sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
        task = {key: rule[key] for key in ("start_xy", "goal_xy", "start_yaw", "goal_yaw", "seed")}
        task.update(task_id=rule["id"], case_id=rule["case_id"], dynamic=False,
                    normal_native_cap=registration["normal_native_cap"], stop_native=registration["stop_native"],
                    pose_stop_radius_m=.34, start_goal_distance_m=math.dist(task["start_xy"], task["goal_xy"]),
                    layout_id=rule["id"])
        result = planner.search(task, field, layout)
        result["public_map"] = layout
        result["public_map_sha256"] = hashlib.sha256(
            json.dumps(layout, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        data.append(result)
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"cases": data, "registered_static_assignments": registration["static_assignments_registered"],
                   "new_physical_steps": 0, "new_formal_outcomes": 0}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
