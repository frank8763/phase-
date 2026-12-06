"""Check each prospectively registered route without integrating a vehicle."""
import hashlib
import json
import math
import os
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, HERE, OUT, ROOT, load


def main():
    assert os.sched_getaffinity(0) == {4}
    manifest = json.loads((OUT / "SOURCE_FREEZE.json").read_text())
    for name, sha in manifest["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
    registration = json.loads((HERE / "REGISTRATION.json").read_text())
    known = json.loads((ROOT / registration["baseline_field"]).read_text())
    planner = load(EXP / "v2394_north_south_static_course/screen.py")
    planner.FLOOR = registration["design_floor_m"]
    results = []
    for rule in registration["cases"]:
        rectangles = [row.copy() for row in known["known_rectangles"]]
        for index, rectangle in rule["replace_rectangles"].items():
            assert min(rectangle[2:]) > 0.
            rectangles[int(index)] = rectangle
        layout = {"layout_id": rule["id"], "known_rectangles": rectangles, "known_circles": known["known_circles"]}
        field = SimpleNamespace(half=np.array([.44, .375]), center_local=np.array([.30, 0.]),
                                rectangles=np.asarray(rectangles), circles=np.asarray(layout["known_circles"]),
                                sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
        task = {key: rule[key] for key in ("case_id", "start_xy", "goal_xy", "start_yaw", "goal_yaw", "seed")}
        task.update(task_id=rule["id"], layout_id=rule["id"], dynamic=False,
                    normal_native_cap=registration["normal_native_cap"], stop_native=registration["stop_native"],
                    pose_stop_radius_m=.34, start_goal_distance_m=math.dist(task["start_xy"], task["goal_xy"]))
        outcome = planner.search(task, field, layout)
        outcome["public_map"] = layout
        outcome["public_map_sha256"] = hashlib.sha256(json.dumps(layout, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        results.append(outcome)
        print(rule["id"], outcome["status"], flush=True)
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"cases": results, "prospective_method_slots": len(results) * 4,
                   "new_physical_steps": 0, "new_formal_assignments": 0}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
