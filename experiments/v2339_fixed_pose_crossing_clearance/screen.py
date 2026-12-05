"""Measure actor separation for fixed recorded poses without a vehicle model."""
import hashlib
import json
import math
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2339_fixed_pose_crossing_clearance"
SAVED = ROOT / "runs/v2337_dynamic_reference_certificates/drive/RESULT.json"
SCOPES = {"pi_over_2": "v2299_visible_crossing_reference", "three_pi_over_2": "v2332_dynamic_alternate_phase"}
TICKS = (3500, 4000, 4500, 5000)
HALF = np.array([.44, .375])
RADIUS = .1


def clearance(body, actor):
    yaw = math.atan2(2*(body[3]*body[6]+body[4]*body[5]), 1-2*(body[5]**2+body[6]**2))
    c, s = math.cos(yaw), math.sin(yaw)
    local = (actor-body[:2]) @ np.array([[c, -s], [s, c]])
    excess = abs(local) - HALF
    return np.linalg.norm(np.maximum(excess, 0), axis=-1) + np.minimum(excess.max(axis=-1), 0) - RADIUS


def sample(batch, evidence):
    path = ROOT / "runs" / batch / "visible_crossing_B/REFERENCE/drive/vehicle/NATIVE_TRACE.npz"
    fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
    assert fingerprint == evidence["input_sha256"][str(path.relative_to(ROOT))]
    fixed = []
    with np.load(path, allow_pickle=False) as trace:
        for row in evidence["certified_samples"]:
            tick = row["native_tick"]
            if tick not in TICKS:
                continue
            begin = tick-1
            times = trace["time"][begin:begin+2201]
            assert len(times) == 2201 and np.allclose(np.diff(times), .01, atol=1e-10)
            gap = clearance(trace["qpos"][begin], trace["mocap_pos"][begin:begin+2201, 0, :2])
            weakest = int(np.argmin(gap))
            fixed.append({"native_tick": tick, "frozen_reference_xy": row["reference_xy"],
                          "nominal_minimum_actor_separation_m": float(gap[weakest]),
                          "nominal_minimum_at_s": float(times[weakest]),
                          "nominal_lower_with_original_step_margin_m": float(gap[weakest]-.002),
                          "original_dynamic_hold_certificate_m": {
                              name: method["certificates"][0]["dynamic_minimum_raw_m"]
                              for name, method in row["methods"].items()}})
    assert tuple(row["native_tick"] for row in fixed) == TICKS
    return {"trace_sha256": fingerprint, "samples": fixed}


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {4}
    saved = json.loads(SAVED.read_text())["reference_certificates"]
    reference = {phase: sample(batch, saved[phase]) for phase, batch in SCOPES.items()}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"new_physical_steps": 0, "geometry_only": True, "no_brake_dynamics": True,
                   "new_formal_assignments": 0, "reference": reference}, stream, indent=2, allow_nan=False)
        stream.write("\n")
