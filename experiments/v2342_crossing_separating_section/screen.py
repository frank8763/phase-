"""Continuous upper bound on vehicle clearance across the actor's x line."""
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "runs/v2299_visible_crossing_reference"
OUT = ROOT / "runs/v2342_crossing_separating_section"
sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
from exact_footprint import pose_values

HALF = np.array([.44, .375])
FLOOR = .24353421020226934
STEP_MARGIN = .002
LOWER, UPPER = -5., 5.


def actor_capsule_gap(y, yaw, actor):
    y0 = actor["anchor_xy"][1] - actor["amplitude_m"]
    y1 = actor["anchor_xy"][1] + actor["amplitude_m"]
    c, s = np.cos(yaw), np.sin(yaw)
    endpoint = np.array([y0, y1])[None, :] - y[:, None]
    residual = abs(np.stack((endpoint*s[:, None], endpoint*c[:, None]), axis=2)) - HALF
    endpoint_gap = np.linalg.norm(np.maximum(residual, 0), axis=2).min(axis=1)

    corners = np.array([[-1, -1], [-1, 1], [1, 1], [1, -1]]) * HALF
    corner_x = c[:, None]*corners[:, 0] - s[:, None]*corners[:, 1]
    corner_y = y[:, None] + s[:, None]*corners[:, 0] + c[:, None]*corners[:, 1]
    along = np.maximum.reduce((y0-corner_y, corner_y-y1, np.zeros_like(corner_y)))
    corner_gap = np.hypot(corner_x, along).min(axis=1)
    # The vertical segment is on the body's center line. The half-width of
    # that slice is bounded by both faces in the local rectangular frame.
    vertical_half = np.minimum(HALF[0]/np.maximum(abs(s), 1e-30), HALF[1]/np.maximum(abs(c), 1e-30))
    intersects = (y+vertical_half >= y0) & (y-vertical_half <= y1)
    segment_gap = np.where(intersects, 0., np.minimum(endpoint_gap, corner_gap))
    return np.maximum(segment_gap-actor["radius_m"], 0)


def check_capsule(actor):
    y = np.linspace(LOWER, UPPER, 33)
    yaw = np.linspace(0, math.pi, 16, endpoint=False)
    y, yaw = [item.ravel() for item in np.meshgrid(y, yaw)]
    along = np.linspace(actor["anchor_xy"][1]-actor["amplitude_m"],
                        actor["anchor_xy"][1]+actor["amplitude_m"], 441)
    delta = along[None, :] - y[:, None]
    local = np.stack((delta*np.sin(yaw[:, None]), delta*np.cos(yaw[:, None])), axis=2)
    sampled = np.maximum(np.linalg.norm(np.maximum(abs(local)-HALF, 0), axis=2).min(axis=1)-actor["radius_m"], 0)
    analytic = actor_capsule_gap(y, yaw, actor)
    assert np.max(analytic-sampled) <= 1e-12
    assert np.max(sampled-analytic) <= (along[1]-along[0])/2 + 1e-12
    return {"sampled_poses": len(y), "sampled_actor_centers": len(along),
            "maximum_sample_upper_gap_m": float(np.max(sampled-analytic))}


def one_grid(field, actor, linear_step, angle_deg):
    y_grid = np.linspace(LOWER, UPPER, round((UPPER-LOWER)/linear_step)+1)
    headings = np.linspace(0, math.pi, round(180/angle_deg), endpoint=False)
    y, yaw = [item.ravel() for item in np.meshgrid(y_grid, headings, indexing="ij")]
    values = np.empty(len(y))
    for begin in range(0, len(y), 4096):
        part = slice(begin, begin+4096)
        poses = np.column_stack((np.full_like(y[part], actor["anchor_xy"][0]), y[part], yaw[part]))
        static = np.maximum(0., pose_values(field, poses))
        values[part] = np.minimum(static, actor_capsule_gap(y[part], yaw[part], actor))

    # Nonnegative separation is 1-Lipschitz under Hausdorff body motion.
    # The furthest body point during a turn moves by at most radius*d_yaw.
    correction = linear_step/2 + float(np.linalg.norm(HALF))*math.radians(angle_deg)/2 + 1e-9
    split = actor["anchor_xy"][1]
    assert np.any(np.isclose(y_grid, split, rtol=0., atol=1e-12))
    result = {}
    for label, selection in (("upper", y >= split - 1e-12), ("lower", y <= split + 1e-12)):
        indexes = np.flatnonzero(selection)
        top = indexes[np.argmax(values[indexes])]
        result[label] = {"best_sample_pose": [actor["anchor_xy"][0], float(y[top]), float(yaw[top])],
                         "best_sample_m": float(values[top]),
                         "continuous_upper_m": float(values[top]+correction),
                         "sample_count_at_gate": int(np.count_nonzero(values[indexes] >= FLOOR+STEP_MARGIN))}
    result["sample_count"] = len(y)
    result["continuous_correction_m"] = correction
    return result


def main():
    assert os.sched_getaffinity(0) == {4}
    tasks = RUN / "TASKS.json"
    setup = RUN / "visible_crossing_B/REFERENCE/drive/vehicle/SETUP.json"
    task = json.loads(tasks.read_text())["tasks"]["visible_crossing_B"]
    known = json.loads(setup.read_text())["known"]
    actor = task["actor"]
    assert actor["axis_xy"] == [0., 1.] and task["start_xy"][0] < actor["anchor_xy"][0] < task["goal_xy"][0]
    field = SimpleNamespace(half=HALF, center_local=np.zeros(2), rectangles=np.asarray(known["known_rectangles"]),
                            circles=np.asarray(known["known_circles"]), sensor_points=[], sensor_extra=0.,
                            config=SimpleNamespace(lower=LOWER, upper=UPPER))
    report = {"new_physical_steps": 0, "source_sha256": {str(path.relative_to(ROOT)):
              hashlib.sha256(path.read_bytes()).hexdigest() for path in (tasks, setup)},
              "actor_capsule_analytic_crosscheck": check_capsule(actor), "gate_m": FLOOR,
              "original_step_margin_m": STEP_MARGIN,
              "grids": [one_grid(field, actor, .02, 2.), one_grid(field, actor, .005, .5)]}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
