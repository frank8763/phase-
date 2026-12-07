"""Build V2852 public inputs and separate evaluator bindings from fixed data."""

import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "experiments/v2852_confirmation_redesign"
BASE_MAP = "experiments/v855_renewal_worker/KNOWN_FIELD.json"
DWA_CONFIG = "runs/v2294_aligned_curvature/DWA_CONFIG.json"
RUN = ROOT / "runs/v2854_confirmation_input_adapter"
GRID_TEMPLATE = "experiments/v1331_common_static_map/PUBLIC_STATIC_GRID.json"
EDITS = {
    "horizontal_opening": (0, 1, 4),
    "horizontal_approach": (0, 1, 4),
    "vertical_opening": (2, 3, 5),
    "vertical_approach": (2, 3, 5),
}


def read(path):
    return json.loads(path.read_bytes())


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_design():
    manifest = read(DESIGN / "FREEZE_MANIFEST.json")
    for name, expected in manifest["files"].items():
        if digest((ROOT / name).read_bytes()) != expected:
            raise ValueError(f"Frozen registration input changed: {name}")


def public_inputs(layout, reference_sha256):
    known = layout["known"]
    return {
        "layout_id": layout["layout_id"],
        "known_rectangles": [list(row) for row in known["known_rectangles"]],
        "known_circles": [list(row) for row in known["known_circles"]],
        "start_body_xy": list(layout["start_xy"]),
        "start_yaw": layout["start_yaw"],
        "goal_body_xy": list(layout["goal_xy"]),
        "goal_yaw": layout["goal_yaw"],
        "rear_axle_offset_m": layout["rear_axle_offset_m"],
        "reference_sha256": reference_sha256,
    }


def scene_edits(layout, base):
    known = layout["known"]
    if known["known_circles"] != base["known_circles"]:
        raise ValueError("Registered circles differ from the base scene")
    edits = [
        {"base_index": index, "base_xy_half_extents": list(before),
         "registered_xy_half_extents": list(after)}
        for index, (before, after) in enumerate(
            zip(base["known_rectangles"], known["known_rectangles"], strict=True)
        )
        if before != after
    ]
    if tuple(edit["base_index"] for edit in edits) != EDITS[layout["family"]]:
        raise ValueError("Unexpected base rectangle changes")
    return edits


def evaluator_inputs(layout, task, public_sha):
    if task["layout_id"] != layout["layout_id"] or task["native_clock_origin"] != 0:
        raise ValueError("Task/layout or clock binding mismatch")
    phase = task["actor_phase_rad"]
    if task["condition"] == "static":
        if phase is not None:
            raise ValueError("Static task has an actor phase")
        actor = None
    else:
        expected = {"dynamic_A": math.pi / 2, "dynamic_B": 3 * math.pi / 2}
        if phase != expected[task["condition"]]:
            raise ValueError("Actor phase differs from the frozen condition")
        actor = dict(layout["actor"], phase_rad=phase)
        if actor["axis_xy"] not in ([1., 0.], [0., 1.]):
            raise ValueError("Unsupported actor axis")
        speed = actor["amplitude_m"] * actor["omega_rad_s"]
        if speed != actor["maximum_speed_m_s"] or speed > .0715:
            raise ValueError("Actor exceeds the registered speed bound")
    return {
        "task_id": task["task_id"],
        "public_sha256": public_sha,
        "sensor": {"seed": task["sensor_seed"], "call_offset": 0, "cadence_native_ticks": 5},
        "native_clock_origin": 0,
        "actor": actor,
    }
