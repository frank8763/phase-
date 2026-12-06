"""Apply a preregistered local spatial reserve to the original public lattice."""
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, OUT, ROOT, SOURCE, load

BASE, EXTRA, INNER, OUTER = .30, .08, .65, 1.35


def main():
    assert sys.argv[1:] == ["vertical-reserve", "screen"] and os.sched_getaffinity(0) == {4}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    for name, sha in json.loads((OUT / "SOURCE_READBACK.json").read_text())["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
    old = next(case for case in json.loads((SOURCE / "drive/RESULT.json").read_text())["cases"]
               if case["task"]["task_id"] == "vertical_offset_corridor")
    assert old["status"] == "PLANNED_FULL_POSE"
    planner = load(EXP / "v2394_north_south_static_course/screen.py", "vertical_reserve_lattice")
    exact = planner.exact_footprint
    task = {name: value for name, value in old["task"].items()
            if name not in ("path", "frame", "continuous_static_clearance_lower_m", "path_length_m")}
    known = old["public_map"]
    field = SimpleNamespace(half=np.asarray([.44, .375]), center_local=np.asarray([.30, 0.]),
                            rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
                            sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))

    def adjusted(geometry_field, poses):
        candidate = np.asarray(poses)
        y = candidate[:, 1] + .30 * np.sin(candidate[:, 2])
        penalty = EXTRA * np.clip((OUTER - abs(y)) / (OUTER - INNER), 0., 1.)
        return exact.pose_values(geometry_field, candidate) - penalty

    geometry = SimpleNamespace(pose_values=adjusted)
    planner.exact_footprint, planner.FLOOR = geometry, BASE
    result = planner.search(task, field, known)
    if result["status"] in ("PLANNED_FULL_POSE", "CONTINUOUS_CLEARANCE_REJECTED"):
        # The inherited interpolation bounds footprint displacement to 0.004 m
        # from a sample. The floor penalty has Lipschitz slope EXTRA/(OUTER-INNER).
        correction = .004 * EXTRA / (OUTER - INNER)
        combined = result["continuous_clearance_m"] - correction
        result["continuous_clearance_less_reserve_m"] = combined
        result["reserve_interpolation_correction_m"] = correction
        if result["status"] == "PLANNED_FULL_POSE":
            route = np.asarray(result["task"]["path"])
            clearance = planner.route_clearance(route, known, exact)
            result["task"]["continuous_static_clearance_lower_m"] = clearance
            result["continuous_static_clearance_m"] = clearance
            if combined < BASE:
                result["status"] = "CONTINUOUS_RESERVE_REJECTED"
    report = OUT / "drive/RESULT.json"
    report.parent.mkdir()
    report.write_text(json.dumps({"passed": True, "result": result, "base_floor_m": BASE,
                                  "local_extra_reserve_m": EXTRA, "full_reserve_abs_y_m": INNER,
                                  "zero_reserve_abs_y_m": OUTER, "new_physical_steps": 0,
                                  "new_formal_outcomes": 0}, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
