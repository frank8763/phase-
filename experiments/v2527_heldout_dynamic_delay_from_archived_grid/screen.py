"""Reduce the verified archived delay grid and check its selected row independently."""
import hashlib
import json
import math
import os

import numpy as np

from dispatch import EXP, GEOMETRY, OUT, REG, ROOT, TRACE, load

FLOOR, DT, TIMING_ERROR = .24353421020226934, .01, .5


def read(path):
    return json.loads(path.read_bytes())


def compute():
    registration, archive = read(REG), read(GEOMETRY)
    actor = registration["actor"]
    speed = max(actor["maximum_speed_m_s"], math.nextafter(actor["amplitude_m"]*actor["omega_rad_s"], math.inf))
    assert abs(speed-actor["maximum_speed_m_s"]) <= 1e-12 and registration["forecast_floor_m"] == FLOOR
    phases = registration["registered_conditions"]
    candidates = archive["conditions"]
    assert [row["condition"] for row in candidates] == phases
    assert all([r["wait_s"] for r in row["fixed_wait_screens"]] == list(range(41)) for row in candidates)
    grid = []
    for wait in range(41):
        robust = {}
        for row in candidates:
            data = row["fixed_wait_screens"][wait]
            history = min(data["hold_lower_m"]-speed*DT/2., data["motion_lower_m"], data["stop_lower_m"])
            robust[row["condition"]["id"]] = history-speed*TIMING_ERROR
        grid.append({"wait_s": wait, "lower_by_phase_m": robust, "worst_lower_m": min(robust.values())})
    chosen = max(grid, key=lambda row: (row["worst_lower_m"], -row["wait_s"]))
    wait = chosen["wait_s"]

    geometry = load(EXP/"v2370_b_phase_reference_geometry/screen.py")
    with np.load(TRACE, allow_pickle=False) as trace, np.load(TRACE.with_name("INITIAL_STATE.npz"), allow_pickle=False) as initial:
        poses, clocks = trace["qpos"], trace["time"]
        q0 = initial["state"][1:1+poses.shape[1]]
    assert np.allclose(np.diff(clocks), DT, rtol=0, atol=1e-10)
    hold_times = np.arange(wait*100+1)*DT
    center, axis = np.asarray(actor["anchor_xy"]), np.asarray(actor["axis_xy"])
    errors = {}
    for condition in phases:
        phase = condition["phase_rad"]

        def actor_at(t):
            distance = actor["amplitude_m"]*np.sin(actor["omega_rad_s"]*t+phase)
            return center+distance[:,None]*axis

        movement = geometry.clearance(poses, actor_at(clocks+wait), actor)-.002
        stationary = np.broadcast_to(q0, (len(hold_times), len(q0)))
        hold = geometry.clearance(stationary, actor_at(hold_times), actor)-.002
        stop = registration["stop_native"]
        assert stop == 2200 and len(movement)>stop
        independently = min(float(hold.min())-speed*DT/2., float(movement[:-stop].min()),
                            float(movement[-stop:].min()))-speed*TIMING_ERROR
        key = condition["id"]
        errors[key] = abs(independently-chosen["lower_by_phase_m"][key])
    assert max(errors.values()) <= 1e-10
    return {"chosen_common_delay": chosen, "forecast_floor_m": FLOOR,
            "timing_perturbation_seconds": TIMING_ERROR, "selected_row_recompute_error_m": errors,
            "eligible_for_prospective_reference_planning": chosen["worst_lower_m"] >= FLOOR,
            "grid": grid, "new_physical_steps": 0, "new_formal_outcomes": 0}


def main():
    assert os.sched_getaffinity(0) == {4}
    for name, expected in read(OUT/"SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected, name
    with (OUT/"drive/RESULT.json").open("x") as stream:
        json.dump(compute(), stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
