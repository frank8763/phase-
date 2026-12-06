"""Test two registered actor phases against the verified measured new-map route."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

from dispatch import EXP, HERE, OUT, PARENT, ROOT, load


def main():
    assert os.sched_getaffinity(0) == {4}
    read = lambda path: json.loads(path.read_bytes())
    source = read(OUT / "SOURCE_READBACK.json")["files"]
    assert all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha for name,sha in source.items())
    reg = read(HERE / "REGISTRATION.json")
    case = reg["layout_id"]
    scope = PARENT / case / "REFERENCE/drive"
    vehicle = scope / "vehicle"
    setup = read(vehicle / "SETUP.json")
    result = read(scope / "RESULT.json")
    assert result["development_pose_arrival"] and result["stop_native"] == reg["stop_native"]
    assert all(read(scope / (key+".json"))["passed"] for key in ("TRACE_AUDIT","REPLAY","INDEPENDENT_AUDIT"))
    actor = reg["actor"]
    assert abs(actor["omega_rad_s"]*actor["amplitude_m"] - actor["maximum_speed_m_s"]) <= 1.e-12
    anchor, axis = np.asarray(actor["anchor_xy"]), np.asarray(actor["axis_xy"])
    assert np.linalg.norm(axis) == 1.
    rect, circ = setup["known"]["known_rectangles"], setup["known"]["known_circles"]
    geometry = load(EXP / "v2370_b_phase_reference_geometry/screen.py")
    ranges = load(EXP / "v2355_crossing_a_visible_start/screen.py")
    course = load(EXP / "v2299_visible_crossing_reference/scene.py")
    offsets = np.linspace(-actor["amplitude_m"], actor["amplitude_m"], 2201)
    sweep = anchor + offsets[:,None]*axis
    radius = actor["radius_m"]
    sweep_clear = float(course.point_clearance(sweep, rect, circ).min()-radius-(offsets[1]-offsets[0])/2)
    protect = float(np.linalg.norm(np.maximum(abs(sweep)-.8,0.),axis=1).min()-radius-.0005)
    raw_start = np.asarray(setup["case"]["start_xy"])
    known = ranges.sampled_ranges(raw_start, rect, circ)
    assert -2.8 <= anchor[0] <= -2.1 and axis[0] == 0.
    strip = -2.8-raw_start[0]-.44-radius-.002
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        vehicle / "INITIAL_STATE.npz", allow_pickle=False
    ) as initial:
        time, poses = trace["time"], trace["qpos"]
        assert len(time) == result["actual_native"] and np.allclose(np.diff(time), .01, atol=1.e-10, rtol=0.)
        initial_pose = initial["state"][1:1+poses.shape[1]]
        assert np.array_equal(initial_pose[:2],raw_start)
    print("static trace paired to", reg["layout_id"], len(time), "steps")
    checks = []
    for condition in reg["registered_conditions"]:
        phase = condition["phase_rad"]

        def motion(clock):
            return anchor + (actor["amplitude_m"]*np.sin(actor["omega_rad_s"]*clock + phase))[:,None]*axis

        raw_world = ranges.sampled_ranges(raw_start, rect, [*circ, [*motion(np.array([0.]))[0], radius]])
        visible = np.flatnonzero((known-raw_world > .1201) & (raw_world > .11) & (raw_world < 2.88)).tolist()
        matrix = []
        grid = reg["wait_grid_seconds"]
        for wait in range(grid["first"], grid["last"]+1, grid["increment"]):
            hold_times = np.arange(wait*100+1)*.01
            held_pose = np.broadcast_to(initial_pose, (len(hold_times),len(initial_pose)))
            hold = float(geometry.clearance(held_pose,motion(hold_times),actor).min()-.002)
            moving = geometry.clearance(poses, motion(time+wait), actor)-.002
            matrix.append({"wait_s": wait, "hold_lower_m": hold,
                           "motion_lower_m": float(moving[:-reg["stop_native"]].min()),
                           "stop_lower_m": float(moving[-reg["stop_native"]:].min()),
                           "minimum_m": float(min(hold,moving.min()))})
        first = next((row for row in matrix if row["minimum_m"] >= reg["minimum_reference_lower_m"]), None)
        eligible = (first is not None and bool(visible) and sweep_clear >= reg["static_swept_actor_floor_m"]
                    and protect >= .15 and strip >= reg["forecast_floor_m"])
        checks.append({"condition": condition, "initial_visible_rays": visible,
                       "eligible_for_native_zero_dynamic_scene": eligible,
                       "first_offline_wait_witness": first, "fixed_wait_screens": matrix})
    output = OUT / "drive/RESULT.json"
    with output.open("x") as stream:
        json.dump({"source_layout_id": case, "actor_sweep_static_lower_m": sweep_clear,
                   "actor_sweep_protected_junction_lower_m": protect, "public_strip_lower_m": float(strip),
                   "conditions": checks, "new_physical_steps": 0, "new_formal_outcomes": 0},
                  stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
