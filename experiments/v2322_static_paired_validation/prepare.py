"""Freeze static routes using shared vehicle geometry alone."""
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2322_static_paired_validation"
sys.path.insert(0, str(ROOT / "experiments/v2282_paired_long_horizon"))
from prepare_route import KNOWN, route_clearance, sha
sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
import exact_footprint


def candidate(name, rear, yaw, curvature, length, known):
    span = np.linspace(0, length, math.ceil(length / 0.025) + 1)
    headings = yaw + curvature * span
    if curvature:
        x = rear[0] + (np.sin(headings) - math.sin(yaw)) / curvature
        y = rear[1] + (math.cos(yaw) - np.cos(headings)) / curvature
    else:
        x = rear[0] + span * math.cos(yaw)
        y = rear[1] + span * math.sin(yaw)
    poses = np.column_stack((x, y, headings))
    centers = poses[:, :2] + 0.3 * np.column_stack((np.cos(headings), np.sin(headings)))
    bare = route_clearance(poses, known, exact_footprint)
    raster = bare - 0.151 - math.hypot(0.025, 0.025)
    return {
        "task_id": name, "case_id": "WEST_EAST", "seed": 10060001,
        "dynamic": False, "start_xy": centers[0].tolist(), "goal_xy": centers[-1].tolist(),
        "start_yaw": yaw, "goal_yaw": float(headings[-1]), "path": poses.tolist(),
        "frame": "rear_axle", "path_length_m": length, "curvature_m_inv": curvature,
        "normal_native_cap": 5000, "stop_native": 2200,
        "continuous_static_clearance_lower_m": bare,
        "buffered_raster_clearance_lower_m": raster, "geometric_screen_pass": bare >= 0.275 and raster > 0,
    }


def main():
    assert os.sched_getaffinity(0) == {4}
    known = json.loads(KNOWN.read_text())
    layouts = {
        "east_passage_offset": [
            ((-0.55, -1.08), math.pi / 2, 0.0, 1.56),
            ((-0.59, -1.04), math.pi / 2, 0.0, 1.48),
        ],
        "southwest_gentle_turn": [
            ((-4.30, -1.60), 0.0, 0.22, 1.80),
            ((-4.30, -1.85), 0.0, 0.22, 1.80),
        ],
    }
    screened = {
        key: [candidate(key, *layout, known) for layout in layouts[key]] for key in layouts
    }
    chosen = {}
    for key, rows in screened.items():
        for index, row in enumerate(rows):
            row.update(candidate_number=index + 1, selected=False)
        if first := next((row for row in rows if row["geometric_screen_pass"]), None):
            first["selected"] = True
            chosen[key] = first
    common = {"known_field_sha256": sha(KNOWN), "physical_steps": 0}
    for file, payload in (
        ("GEOMETRY.json", dict(common, geometric_floor_m=0.275, candidates=screened)),
        ("TASKS.json", dict(common, tasks=chosen)),
    ):
        with (OUT / file).open("x") as stream:
            json.dump(payload, stream, indent=2, allow_nan=False)
            stream.write("\n")
    for key, rows in screened.items():
        print(key, [(r["continuous_static_clearance_lower_m"], r["selected"]) for r in rows])
    if set(chosen) != set(layouts):
        raise SystemExit("A registered task family has no geometry-qualified candidate")


if __name__ == "__main__":
    main()
