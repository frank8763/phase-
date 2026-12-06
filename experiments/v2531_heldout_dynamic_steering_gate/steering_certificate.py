"""Use the original steerable production certificate with a timed actor outer set."""
import hashlib
import math

import numpy as np

PREFIX, STOP, FORECAST = 5, 2200, 2300
FLOOR = .24353421020226934


def digest(values):
    return hashlib.sha256(np.ascontiguousarray(values, dtype="<f8").tobytes()).hexdigest()


def evaluate(production, predictor_root, request, gate, geometry, forecast):
    v, w = request
    assert math.isfinite(v) and math.isfinite(w) and 0. <= v <= .1 and abs(w) <= v/1.32+1e-12
    code, metrics, trace, root = production.trace(predictor_root, v, w, capture=True)
    assert code == 0 and trace.shape == (PREFIX+STOP, 12) and np.isfinite(trace).all()
    assert forecast["lo"].shape == forecast["hi"].shape
    assert forecast["lo"].shape[0] == FORECAST+1 and forecast["tracked_at_s"] == predictor_root["sim_time"]
    poses = np.vstack((root["state"][:3], trace[:, :3]))
    overlap = len(poses)
    lo, hi = forecast["lo"][:overlap], forecast["hi"][:overlap]
    assert np.all(lo <= hi)
    lower = geometry.GEOMETRY.dynamic_lower(geometry.motion_tracker, gate.footprint, poses, lo, hi)-.002
    actor_motion, actor_stop = float(lower[:PREFIX+1].min()), float(lower[PREFIX+1:].min())
    static_motion, static_stop, legal = map(float, metrics)
    return {
        "motion_native": PREFIX, "stop_native": STOP, "request": [v, w], "legal": bool(legal),
        "static_motion_m": static_motion, "static_stop_m": static_stop,
        "actor_motion_m": actor_motion, "actor_stop_m": actor_stop,
        "required_m": FLOOR,
        "admitted": bool(legal and min(static_motion, static_stop, actor_motion, actor_stop) >= FLOOR),
        "trace_sha256": digest(trace), "outer_shape": list(lo.shape),
        "outer_lower_sha256": digest(lo), "outer_upper_sha256": digest(hi),
    }, trace, root, poses, lower
