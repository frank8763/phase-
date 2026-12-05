"""Prove or refute an orientation-independent enclosure on the known B map."""
import hashlib
import json
import math
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "runs/v2299_visible_crossing_reference"
OUT = ROOT / "runs/v2343_crossing_start_enclosure"
INSCRIBED = .375
FLOORS = (.15, .24353421020226934)
ROOM = 5.


def spread(radius, deviation):
    return math.sqrt(max(0., radius*radius-deviation*deviation)) if deviation <= radius else None


def cover(known, actor, free_axis, fixed, span, margin):
    axis = 1-free_axis
    intervals = []

    def add(label, lo, hi):
        lo, hi = max(span[0], lo), min(span[1], hi)
        if lo <= hi:
            intervals.append({"feature": label, "low": lo, "high": hi})

    add("room_low", -ROOM, -ROOM+margin)
    add("room_high", ROOM-margin, ROOM)
    if ROOM-abs(fixed) <= margin:
        add("room_transverse_wall", -ROOM, ROOM)

    for i, rectangle in enumerate(known["known_rectangles"]):
        distance = max(0., abs(fixed-rectangle[axis])-rectangle[2+axis])
        extra = spread(margin, distance)
        if extra is not None:
            half = rectangle[2+free_axis] + extra
            add(f"static_rectangle_{i}", rectangle[free_axis]-half, rectangle[free_axis]+half)

    for i, circle in enumerate(known["known_circles"]):
        extra = spread(circle[2]+margin, abs(fixed-circle[axis]))
        if extra is not None:
            add(f"static_circle_{i}", circle[free_axis]-extra, circle[free_axis]+extra)

    center = actor["anchor_xy"]
    radius = actor["radius_m"] + margin
    sweep = actor["amplitude_m"]
    transverse_extent = sweep if axis == 1 else 0.
    extra = spread(radius, max(0., abs(fixed-center[axis])-transverse_extent))
    if extra is not None:
        extent = (sweep if free_axis == 1 else 0.) + extra
        add("actor_swept_capsule", center[free_axis]-extent, center[free_axis]+extent)

    end = span[0]
    gaps = []
    for interval in sorted(intervals, key=lambda item: item["low"]):
        if interval["low"] > end:
            gaps.append([end, interval["low"]])
        end = max(end, interval["high"])
    if end < span[1]:
        gaps.append([end, span[1]])
    return {"candidate_obstacle_intervals": intervals, "uncovered_spans": gaps}


def main():
    assert os.sched_getaffinity(0) == {4}
    paths = [RUN / "TASKS.json", RUN / "visible_crossing_B/REFERENCE/drive/vehicle/SETUP.json"]
    task = json.loads(paths[0].read_text())["tasks"]["visible_crossing_B"]
    known = json.loads(paths[1].read_text())["known"]
    actor = task["actor"]
    assert actor["axis_xy"] == [0., 1.]
    x0, x1 = -5., actor["anchor_xy"][0]
    y0, y1 = -2.9, 0.
    x_start, y_start = task["start_xy"]
    assert x0 < x_start < x1 and y0 < y_start < y1 and task["goal_xy"][0] > x1
    sides = {"west": (1, x0, (y0, y1)), "east": (1, x1, (y0, y1)),
             "south": (0, y0, (x0, x1)), "north": (0, y1, (x0, x1))}
    result = {"new_physical_steps": 0, "box_xyxy": [x0, y0, x1, y1], "inscribed_radius_m": INSCRIBED,
              "proof_margin_m": .001, "source_sha256": {str(path.relative_to(ROOT)):
              hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}, "gates": {}}
    for floor in FLOORS:
        edges = {label: cover(known, actor, free, fixed, span, INSCRIBED+floor-.001)
                 for label, (free, fixed, span) in sides.items()}
        result["gates"][str(floor)] = {"all_faces_covered_under_gate": all(not value["uncovered_spans"]
                                       for value in edges.values()), "faces": edges}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
