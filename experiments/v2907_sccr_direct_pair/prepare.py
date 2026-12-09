"""Register the SCCR pair and screen its inputs without loading a vehicle."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import runpy
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
DESIGN = ROOT / "experiments/v2852_confirmation_redesign"
sys.path.insert(0, str(DESIGN))
import build


METHODS = ("RP-CCR", "SCCR-CP")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def register():
    assert os.sched_getaffinity(0) == {5}
    base = json.loads(build.BASE_MAP.read_bytes())
    previous = json.loads((DESIGN / "REGISTRATION.json").read_bytes())
    prior_layout_seeds = {row["generator_seed"] for row in previous["layouts"]}
    prior_sensor_seeds = {row["sensor_seed"] for row in
                          json.loads((DESIGN / "TASKS.json").read_bytes())["tasks"]}
    layouts, tasks, arms = [], [], []
    for draw in range(4):
        for family in range(len(build.FAMILIES)):
            layout = build.layout(base, "held_out", family, 40 + draw)
            label = f"S{family + 1}{draw + 1:02}"
            layout.update(layout_id=label, split="sccr_pair")
            layout["known"]["layout_id"] = label
            layouts.append(layout)
            assert layout["generator_seed"] not in prior_layout_seeds
            sensor_seed = layout["generator_seed"] + 300000
            assert sensor_seed not in prior_sensor_seeds
            first = METHODS if (draw + family) % 2 == 0 else METHODS[::-1]
            for condition, phase in (("static", None), ("dynamic_A", math.pi / 2),
                                     ("dynamic_B", 3 * math.pi / 2)):
                key = f"{label}_{condition}"
                order = first if condition != "dynamic_B" else first[::-1]
                tasks.append({"task_id": key, "layout_id": label, "condition": condition,
                              "sensor_seed": sensor_seed, "native_clock_origin": 0,
                              "actor_phase_rad": phase, "method_order": list(order)})
                for index, method in enumerate(order, 1):
                    arms.append({"assignment_id": f"{key}__{method}", "task_id": key,
                                 "layout_id": label, "method": method, "order": index,
                                 "classification": "unexecuted"})
    assert (len(layouts), len(tasks), len(arms)) == (16, 48, 96)
    assert len({row["generator_seed"] for row in layouts}) == 16
    assert len({row["assignment_id"] for row in arms}) == 96
    bound = (HERE / "PROTOCOL.md", Path(__file__), DESIGN / "build.py", DESIGN / "geometry.py",
             DESIGN / "REGISTRATION.json", DESIGN / "TASKS.json", build.BASE_MAP,
             ROOT / "experiments/v855_renewal_worker/exact_footprint.py",
             ROOT / "experiments/v2851_confirmation_preparation_audit/prepare.py")
    build.write_json(OUT / "REGISTRATION.json", {
        "status": "INPUTS_REGISTERED_RUNTIME_QUALIFICATION_REQUIRED",
        "sources": {str(path.relative_to(ROOT)): digest(path) for path in bound},
        "layouts": layouts, "tasks": tasks, "assignments": arms,
    })


def screen():
    assert os.sched_getaffinity(0) == {4}
    import numpy as np
    from geometry import screen as check_geometry

    registry = OUT / "REGISTRATION.json"
    data = json.loads(registry.read_bytes())
    for name, expected in data["sources"].items():
        source = ROOT / name
        if source == Path(__file__):
            source = OUT / "REGISTERED_PREPARATION_SOURCE.py.txt"
        assert digest(source) == expected, name
    pose_values = runpy.run_path(str(ROOT / "experiments/v855_renewal_worker/exact_footprint.py"))["pose_values"]
    sweep = runpy.run_path(str(ROOT / "experiments/v2851_confirmation_preparation_audit/prepare.py"))
    rows = [check_geometry(layout, pose_values, sweep["actor_sweep"], sweep["box_gap"])
            for layout in data["layouts"]]
    rejected = [row["layout_id"] for row in rows if not row["geometry_passed"]]
    report = {
        "registration_sha256": digest(registry), "scope": "input_geometry_only",
        "serialization_source_sha256": digest(Path(__file__)),
        "layouts_checked": len(rows), "rejected_layouts": rejected,
        "unexecuted_assignments_on_rejected_layouts": [row["assignment_id"] for row in data["assignments"]
                                                        if row["layout_id"] in rejected],
        "new_vehicle_steps": 0, "layouts": rows,
    }
    with (OUT / "GEOMETRY.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False, default=np.generic.item)
        stream.write("\n")
    print(json.dumps({"layouts_checked": len(rows), "rejected_layouts": rejected}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("register", "screen"))
    args = parser.parse_args()
    if args.operation == "register":
        register()
    else:
        screen()
