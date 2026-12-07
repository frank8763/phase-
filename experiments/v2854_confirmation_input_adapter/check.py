"""Verify three independent parts of the offline Phase input adapter."""

import argparse
from collections import Counter
import os
import sys
from time import monotonic_ns

from inputs import (
    BASE_MAP, DESIGN, DWA_CONFIG, GRID_TEMPLATE, ROOT, RUN, digest, encode,
    evaluator_inputs, public_inputs, read, scene_edits, verify_design,
)


def raster(known, template):
    """Apply the V2640 conservative cell/shape overlap convention."""
    import numpy as np

    step = template["resolution"]
    left, bottom = template["origin"][:2]
    xx, yy = np.meshgrid(left + (np.arange(template["width"]) + .5) * step,
                         bottom + (np.arange(template["height"]) + .5) * step)
    half = step / 2
    occupied = (xx - half < -5.) | (xx + half > 5.) | (yy - half < -5.) | (yy + half > 5.)
    for x, y, hx, hy in known["known_rectangles"]:
        occupied |= (abs(xx - x) <= hx + half + 1e-12) & (abs(yy - y) <= hy + half + 1e-12)
    for x, y, radius in known["known_circles"]:
        dx, dy = np.maximum(abs(xx - x) - half, 0.), np.maximum(abs(yy - y) - half, 0.)
        occupied |= dx * dx + dy * dy <= radius * radius + 1e-12
    return (occupied.ravel().astype("uint8") * 100).tolist()


def geometry(layouts, paths):
    # The frozen reference module imports only the V2852 builder and NumPy.
    sys.path.insert(0, str(DESIGN))
    from geometry import path_bytes, reference

    template = read(ROOT / GRID_TEMPLATE)
    base = ROOT / template["source"]
    assert base.resolve().is_relative_to(ROOT)
    assert digest(base.read_bytes()) == template["source_sha256"]
    assert raster(read(base), template) == template["data"]
    shape_keys = ("width", "height", "resolution", "origin")
    verified = []
    for layout in layouts.values():
        key = layout["layout_id"]
        path, _, _, _ = reference(layout)
        assert digest(path_bytes(path)) == paths[key]
        public = public_inputs(layout, paths[key])
        data = raster(public, template)
        assert len(data) == template["width"] * template["height"]
        assert set(data) == {0, 100} and data != template["data"]
        grid = {name: template[name] for name in shape_keys}
        grid.update(data=data, public_input_sha256=digest(encode(public)))
        verified.append({
            "layout_id": key,
            "reference_points": len(path),
            "reference_sha256": paths[key],
            "grid_sha256": digest(encode(grid)),
            "occupied_cells": data.count(100),
        })
    return {"legacy_raster_exact": True, "layouts": verified}


def scene(layouts, paths):
    base = read(ROOT / BASE_MAP)
    edits = {key: scene_edits(layout, base) for key, layout in layouts.items()}
    bindings = []
    for task in read(DESIGN / "TASKS.json")["tasks"]:
        key = task["layout_id"]
        public = public_inputs(layouts[key], paths[key])
        bindings.append(evaluator_inputs(layouts[key], task, digest(encode(public))))
    assert len(edits) == 48 and len(bindings) == 144
    assert Counter(len(rows) for rows in edits.values()) == {3: 48}
    assert sum(row["actor"] is None for row in bindings) == 48
    return {"rectangle_edits": edits, "evaluator_bindings": bindings}


def pairing(layouts, paths):
    groups = {}
    for task in read(DESIGN / "TASKS.json")["tasks"]:
        key = task["layout_id"]
        public = public_inputs(layouts[key], paths[key])
        assert set(public) == {
            "layout_id", "known_rectangles", "known_circles", "start_body_xy",
            "start_yaw", "goal_body_xy", "goal_yaw", "rear_axle_offset_m", "reference_sha256",
        }
        polluted = dict(layouts[key], actor={"future_actor_state": "sentinel"}, sensor_seed=-1)
        assert public_inputs(polluted, paths[key]) == public
        item = evaluator_inputs(layouts[key], task, digest(encode(public)))
        groups.setdefault(key, {})[task["condition"]] = item
    for conditions in groups.values():
        assert set(conditions) == {"static", "dynamic_A", "dynamic_B"}
        items = list(conditions.values())
        assert len({row["public_sha256"] for row in items}) == 1
        assert len({row["sensor"]["seed"] for row in items}) == 1
        a = conditions["dynamic_A"]["actor"]
        b = conditions["dynamic_B"]["actor"]
        assert a["phase_rad"] != b["phase_rad"]
        assert {k: v for k, v in a.items() if k != "phase_rad"} == {
            k: v for k, v in b.items() if k != "phase_rad"
        }
    candidates = read(DESIGN / "SOURCE_BINDINGS.json")["entries"]["DWA"]
    expected, = [item["sha256"] for item in candidates if item["path"] == DWA_CONFIG]
    config = ROOT / DWA_CONFIG
    assert digest(config.read_bytes()) == expected
    assert read(config)["min_speed"] == 0.
    old = read(ROOT / "runs/v2851_confirmation_preparation_audit/BLIND_LEDGER.json")["assignments"]
    new = read(DESIGN / "ASSIGNMENTS.json")["assignments"]
    assert Counter(row["classification"] for row in old) == {"unexecuted": 96}
    assert Counter(row["classification"] for row in new) == {"unexecuted": 672}
    return {
        "phase_neutral_public_groups": len(groups),
        "aligned_sensor_seed_groups": len(groups),
        "dwa_config_sha256": expected, "dwa_config_min_speed": 0.,
        "v2850_unexecuted": len(old), "v2852_unexecuted": len(new),
    }


def main():
    checks = {"geometry": (4, geometry), "scene": (5, scene), "pairing": (6, pairing)}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=checks)
    args = parser.parse_args()
    cpu, check = checks[args.check]
    assert os.sched_getaffinity(0) == {cpu}
    started = monotonic_ns()
    verify_design()
    registration = read(DESIGN / "REGISTRATION.json")
    layouts = {row["layout_id"]: row for row in registration["layouts"]}
    prior = read(ROOT / "runs/v2852_confirmation_redesign/GEOMETRY.json")
    checkpoint = read(ROOT / "runs/v2852_confirmation_redesign/CHECKPOINT.json")
    name = "runs/v2852_confirmation_redesign/GEOMETRY.json"
    assert digest((ROOT / name).read_bytes()) == checkpoint["files"][name]
    paths = {row["layout_id"]: row["reference"]["path_sha256"] for row in prior["layouts"]}
    assert set(layouts) == set(paths) and len(layouts) == 48
    RUN.mkdir(exist_ok=True)
    output = check(layouts, paths)
    raw = encode({
        "check": args.check, "cpu": cpu, "started_monotonic_ns": started,
        "finished_monotonic_ns": monotonic_ns(), "results": output,
        "vehicle_steps": 0, "model_loads": 0, "solver_calls": 0, "replay_steps": 0,
    })
    assert len(raw) < 1024**2
    with (RUN / (args.check.upper() + ".json")).open("xb") as stream:
        stream.write(raw)
    print(f"{args.check}: 48 layouts checked on Phase CPU{cpu}")


if __name__ == "__main__":
    main()
