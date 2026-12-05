"""Shared measurement-only gate for the fixed reference motion and its full stop."""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/v2306_crossing_resume"))
from qualify import ACCELERATION, SPEED, TIMES, envelope, load, model_inputs, predict

SCORER = load("v2300_inputs", ROOT / "experiments/v2300_crossing_observability/analyze.py")
GEOMETRY = load("v2305_geometry", ROOT / "experiments/v2305_crossing_brake/screen.py")
import motion_tracker
import union_belief
from exact_footprint import pose_values

KERNEL = load("v1067_prediction", ROOT / "experiments/v1067_causal_replan_brake_reserve/kernel.py")
BASE = load("v1003_prediction_metadata", ROOT / "experiments/v1003_causal_recovery_execution/predictor.py")
PRODUCTION = load("v856_allocator", ROOT / "experiments/v856_nav2_foundation/vehicle_control.py")

motion_tracker.SPEED = union_belief.SPEED = SPEED
motion_tracker.ACCEL = union_belief.ACCEL = ACCELERATION


class Gate:
    def __init__(self, setup):
        self.setup = {key: setup[key] for key in ("known", "limits", "slew_per_second", "actuator_ids")}
        known = self.setup["known"]
        self.rect, self.circ = known["known_rectangles"], known["known_circles"]
        self.footprint = SimpleNamespace(
            half=np.array([.44, .375]), center_local=np.zeros(2),
            rectangles=np.asarray(self.rect), circles=np.asarray(self.circ),
            sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
        self.tracker = motion_tracker.Tracker()
        self.estimate = None

    def observe(self, scan):
        rays = SCORER.measured_rays(scan)
        if self.tracker.bounds is None and not motion_tracker.capsule_constraints(rays, self.rect, self.circ)[2]:
            return
        _, self.estimate = self.tracker.update_rays(rays, self.rect, self.circ, scan["time"])

    def certify(self, origin, forward):
        if self.estimate is None:
            return {"admitted": False, "reason": "NO_CAUSAL_ACTOR_TRACK"}, None

        def allocator(setup):
            return BASE.Metadata.make(PRODUCTION.Adapter, setup)

        states, controls, legal = predict(KERNEL, allocator, self.setup, origin, 100 if forward else 0)
        static = pose_values(self.footprint, states[:, :3])
        lo, hi = envelope(union_belief, self.estimate, True)
        actor = GEOMETRY.dynamic_lower(motion_tracker, self.footprint, states[:, :3], lo, hi)
        lower = float(np.minimum(static, actor).min()) - .002
        receipt = {
            "admitted": bool(legal and lower >= KERNEL.REQUIRED), "minimum_raw_m": lower,
            "static_minimum_raw_m": float(static.min()) - .002,
            "actor_minimum_raw_m": float(actor.min()) - .002,
            "velocity_and_actuator_domain": legal, "required_m": KERNEL.REQUIRED,
            "tracked_at_s": self.estimate["time"], "track_age_s": self.estimate["age_s"],
            "outer_state_cells": self.estimate["outer_state_cells"],
        }
        return receipt, (states, controls)
