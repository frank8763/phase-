"""Check the unchanged actor phases during a fixed, safe stationary observation."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

from dispatch import GEOMETRY, PRIOR, OUT, EXP, ROOT, load


def main():
    assert os.sched_getaffinity(0) == {4}
    read = lambda path: json.loads(path.read_bytes())
    proof = read(OUT / "SOURCE_READBACK.json")["files"]
    assert all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha for name, sha in proof.items())
    reg = read(EXP / "v2515_heldout_dynamic_registration/REGISTRATION.json")
    original = read(PRIOR / "drive/RESULT.json")
    _, selected = read(GEOMETRY / "drive/RESULT.json")["cases"]
    assert selected["task"]["task_id"] == reg["layout_id"] == original["source_layout_id"]
    actor = reg["actor"]
    ranges = load(EXP / "v2355_crossing_a_visible_start/screen.py")
    start = selected["task"]["start_xy"]
    rect = selected["public_map"]["known_rectangles"]
    circles = selected["public_map"]["known_circles"]
    clean = ranges.sampled_ranges(start, rect, circles)
    times = np.arange(801)*.05
    checks = []
    for saved, condition in zip(original["conditions"], reg["registered_conditions"], strict=True):
        assert saved["condition"] == condition and not saved["initial_visible_rays"]
        vec = np.asarray(actor["axis_xy"])
        anchor = np.asarray(actor["anchor_xy"])
        actor_xy = anchor + (actor["amplitude_m"] * np.sin(actor["omega_rad_s"]*times + condition["phase_rad"]))[:,None]*vec
        continuous = 0
        start_visible = None
        frames = []
        for tick, pos in zip(np.arange(801)*5, actor_xy, strict=True):
            world = ranges.sampled_ranges(start, rect, [*circles, [*pos, actor["radius_m"]]])
            visible = np.flatnonzero((clean-world > .1201) & (world > .11) & (world < 2.88)).tolist()
            continuous = continuous+1 if visible else 0
            if start_visible is None and continuous == 3:
                start_visible = int(tick) - 10
            frames.append({"native": int(tick), "geometric_actor_rays": visible})
        qualified = (start_visible is not None and saved["first_offline_wait_witness"] is not None
                     and original["public_strip_lower_m"] >= reg["forecast_floor_m"]
                     and original["actor_sweep_static_lower_m"] >= .15
                     and original["actor_sweep_protected_junction_lower_m"] >= .15)
        checks.append({"condition": condition, "first_three_frame_visibility_native": start_visible,
                       "eligible_for_native_zero_delayed_observer": qualified, "frame_witnesses": frames})
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"conditions": checks, "public_strip_lower_m": original["public_strip_lower_m"],
                   "new_physical_steps": 0, "new_formal_outcomes": 0}, stream, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
