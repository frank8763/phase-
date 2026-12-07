"""Screen registered input geometry with the Phase footprint routine only."""

import argparse
import hashlib
import json
import math
import os
import runpy
from types import SimpleNamespace

import numpy as np

from build import HERE, OUT, ROOT, write_json


HALF_LENGTH = .44
HALF_WIDTH = .375
CORNER_RADIUS = math.hypot(HALF_LENGTH, HALF_WIDTH)
SAMPLES = 2001
TOLERANCE = 1e-10


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_freeze():
    for path, expected in read(HERE / "FREEZE_MANIFEST.json")["files"].items():
        assert sha(ROOT / path) == expected, path


def reference(layout):
    """Return rear-axle path rows with tangent heading and a continuous error bound."""
    heading = layout["start_yaw"]
    assert layout["goal_yaw"] == heading
    rear_offset = layout["rear_axle_offset_m"]
    body_delta = rear_offset * np.array([math.cos(heading), math.sin(heading)])
    start = np.array(layout["start_xy"]) - body_delta
    end = np.array(layout["goal_xy"]) - body_delta
    longitudinal = 0 if layout["family"].startswith("horizontal") else 1
    lateral = 1 - longitudinal
    length = end[longitudinal] - start[longitudinal]
    change = end[lateral] - start[lateral]
    bend = layout["reference_bend_m"]
    t = np.linspace(0., 1., SAMPLES)
    rear = np.empty((SAMPLES, 2))
    rear[:, longitudinal] = start[longitudinal] + length * t
    rear[:, lateral] = start[lateral] + change * (3 * t**2 - 2 * t**3) + bend * np.sin(math.pi * t)**2
    velocity = np.empty_like(rear)
    velocity[:, longitudinal] = length
    velocity[:, lateral] = change * (6 * t - 6 * t**2) + bend * math.pi * np.sin(math.tau * t)
    yaw = np.arctan2(velocity[:, 1], velocity[:, 0])
    body = rear + rear_offset * np.column_stack((np.cos(yaw), np.sin(yaw)))
    assert np.allclose(body[[0, -1]], [layout["start_xy"], layout["goal_xy"]], rtol=0., atol=TOLERANCE)
    assert np.max(np.abs(np.exp(1j * yaw[[0, -1]]) - np.exp(1j * heading))) < TOLERANCE
    max_transverse_derivative = 1.5 * abs(change) + abs(bend) * math.pi
    max_transverse_second_derivative = 6 * abs(change) + 2 * abs(bend) * math.pi**2
    max_yaw_derivative = max_transverse_second_derivative / abs(length)
    max_footprint_derivative = (math.hypot(length, max_transverse_derivative)
                                + (rear_offset + CORNER_RADIUS) * max_yaw_derivative)
    return (
        np.column_stack((rear, yaw, np.ones(SAMPLES))),
        np.column_stack((body, yaw)),
        max_footprint_derivative / (2 * (SAMPLES - 1)) + TOLERANCE,
        max_transverse_second_derivative / length**2,
    )


def path_bytes(path):
    return (json.dumps(path.tolist(), separators=(",", ":"), allow_nan=False) + "\n").encode()


def screen(layout, pose_values, actor_sweep, box_gap):
    known, actor = layout["known"], layout["actor"]
    path, body, interpolation_margin, curvature_upper = reference(layout)
    field = SimpleNamespace(
        half=np.array([HALF_LENGTH, HALF_WIDTH]),
        center_local=np.array([0., 0.]),
        rectangles=np.array(known["known_rectangles"]),
        circles=np.array(known["known_circles"]),
        sensor_points=[],
        sensor_extra=0.,
        config=SimpleNamespace(lower=-5., upper=5.),
    )
    samples = pose_values(field, body)
    nominal_lower = float(samples.min()) - interpolation_margin
    sweep = actor_sweep(actor, known)
    anchor = np.array(actor["anchor_xy"])
    displacement = actor["amplitude_m"] * np.array(actor["axis_xy"])
    actor_lo, actor_hi = anchor - displacement, anchor + displacement
    portal_lo, portal_hi = layout["protected_portal_aabb_xy"]
    portal_gap = box_gap(actor_lo, actor_hi, portal_lo, portal_hi) - actor["radius_m"]
    neighborhood = .10 + .05 * CORNER_RADIUS + TOLERANCE
    endpoints = {}
    for point, sample, heading, endpoint in zip(
        (layout["start_xy"], layout["goal_xy"]),
        (samples[0], samples[-1]),
        (layout["start_yaw"], layout["goal_yaw"]),
        ("start", "goal"),
        strict=True,
    ):
        c, s = abs(math.cos(heading)), abs(math.sin(heading))
        extent = np.array([c * HALF_LENGTH + s * HALF_WIDTH, s * HALF_LENGTH + c * HALF_WIDTH])
        body_lo, body_hi = point - extent, point + extent
        actor_gap = box_gap(actor_lo, actor_hi, body_lo, body_hi) - actor["radius_m"]
        endpoints[endpoint] = {
            "nominal_static_m": float(sample),
            "nominal_actor_sweep_m": actor_gap,
            "neighborhood_minimum_lower_m": float(min(sample, actor_gap) - neighborhood),
        }

    # Diagnostic encounter witness. The evaluator looks at the closest route
    # sample to the actor's crossing station. The controller never receives it.
    active_axis = actor["axis_xy"].index(1.)
    crossing_axis = 1 - active_axis
    index = int(np.argmin(abs(body[:, crossing_axis] - anchor[crossing_axis])))
    closest_actor_point = anchor.copy()
    closest_actor_point[active_axis] = np.clip(body[index, active_axis], actor_lo[active_axis], actor_hi[active_axis])
    nominal_body_center_on_sweep = float(np.linalg.norm(body[index, :2] - closest_actor_point))

    checks = {
        "actor_static_and_boundary_sweep": sweep["minimum_m"] >= .15 + TOLERANCE,
        "actor_historical_junction": sweep["historical_junction_square_diagnostic_m"] >= .15 + TOLERANCE,
        "actor_actual_layout_portal": portal_gap >= .15 + TOLERANCE,
        "start_neighborhood": endpoints["start"]["neighborhood_minimum_lower_m"] >= .15,
        "goal_neighborhood": endpoints["goal"]["neighborhood_minimum_lower_m"] >= .15,
        "reference_continuous_nominal_clearance": nominal_lower >= .26,
        "rear_axle_continuous_curvature": curvature_upper <= 1 / 1.32,
    }
    return {
        "layout_id": layout["layout_id"],
        "split": layout["split"],
        "family": layout["family"],
        "actor_sweep": sweep,
        "actor_portal_lower_m": portal_gap,
        "body_center_to_actor_sweep_at_crossing_sample_m": nominal_body_center_on_sweep,
        "endpoints": endpoints,
        "reference": {
            "coordinates": "rear_axle_xy_yaw_forward_gear",
            "sample_count": SAMPLES,
            "path_sha256": hashlib.sha256(path_bytes(path)).hexdigest(),
            "sample_minimum_m": float(samples.min()),
            "nearest_sample_footprint_motion_bound_m": interpolation_margin,
            "continuous_clearance_lower_m": nominal_lower,
            "continuous_curvature_upper_m_inv": curvature_upper,
        },
        "checks": checks,
        "geometry_passed": all(checks.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", metavar="LAYOUT_ID", help="emit only the public rear-axle reference")
    args = parser.parse_args()
    assert os.sched_getaffinity(0) == {4}
    verify_freeze()
    layouts = read(HERE / "REGISTRATION.json")["layouts"]
    if args.reference:
        import sys

        match, = (layout for layout in layouts if layout["layout_id"] == args.reference)
        sys.stdout.buffer.write(path_bytes(reference(match)[0]))
        return
    pose_values = runpy.run_path(str(ROOT / "experiments/v855_renewal_worker/exact_footprint.py"))["pose_values"]
    sweep = runpy.run_path(str(ROOT / "experiments/v2851_confirmation_preparation_audit/prepare.py"))
    rows = [screen(layout, pose_values, sweep["actor_sweep"], sweep["box_gap"]) for layout in layouts]
    rejected = [row["layout_id"] for row in rows if not row["geometry_passed"]]
    summary = {
        "layouts_checked": len(rows),
        "layouts_passing_input_geometry": len(rows) - len(rejected),
        "rejected_layouts": rejected,
        "minimum_actor_static_m": min(row["actor_sweep"]["minimum_m"] for row in rows),
        "minimum_actor_portal_m": min(row["actor_portal_lower_m"] for row in rows),
        "minimum_actor_historical_junction_m": min(row["actor_sweep"]["historical_junction_square_diagnostic_m"] for row in rows),
        "minimum_endpoint_neighborhood_m": min(item["neighborhood_minimum_lower_m"] for row in rows for item in row["endpoints"].values()),
        "minimum_continuous_route_m": min(row["reference"]["continuous_clearance_lower_m"] for row in rows),
        "maximum_curvature_upper_m_inv": max(row["reference"]["continuous_curvature_upper_m_inv"] for row in rows),
        "maximum_nominal_body_center_to_actor_sweep_at_crossing_sample_m": max(row["body_center_to_actor_sweep_at_crossing_sample_m"] for row in rows),
    }
    write_json(OUT / "GEOMETRY.json", {
        "scope": "input geometry only, no dynamic feasibility or physical qualification",
        "numpy_version": np.__version__,
        "new_vehicle_steps": 0,
        "summary": summary,
        "layouts": rows,
    })
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
