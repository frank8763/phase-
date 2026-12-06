"""Choose a shared, timing-robust reference delay on the archived measured poses."""
import hashlib
import json
import os

import numpy as np

from dispatch import EXP, GEOMETRY, OUT, REG, ROOT, TRACE, load

FLOOR = .24353421020226934
PERTURBATION = .5
DT = .01


def main():
    assert os.sched_getaffinity(0) == {4}
    read = lambda path: json.loads(path.read_bytes())
    for name, expected in read(OUT/"SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected, name
    registration, prior = read(REG), read(GEOMETRY)
    actor = registration["actor"]
    speed = actor["maximum_speed_m_s"]
    assert actor["amplitude_m"]*actor["omega_rad_s"] == speed and registration["forecast_floor_m"] == FLOOR
    geometry = load(EXP/"v2370_b_phase_reference_geometry/screen.py")
    with np.load(TRACE, allow_pickle=False) as trace, np.load(
        TRACE.with_name("INITIAL_STATE.npz"), allow_pickle=False,
    ) as initial:
        clocks, poses = trace["time"], trace["qpos"]
        initial_pose = initial["state"][1:1+poses.shape[1]]
    assert np.allclose(np.diff(clocks), DT, rtol=0, atol=1e-10)
    stop = registration["stop_native"]
    assert len(poses) > stop == 2200
    anchor, axis = np.asarray(actor["anchor_xy"]), np.asarray(actor["axis_xy"])

    def actor_at(clock, phase):
        return anchor + (actor["amplitude_m"]*np.sin(actor["omega_rad_s"]*clock+phase))[:, None]*axis

    grid = []
    crosscheck = 0.
    for wait in range(41):
        bounds = {}
        stationary_time = np.arange(wait*100+1)*DT
        stationary = np.broadcast_to(initial_pose, (len(stationary_time), len(initial_pose)))
        for condition, archived in zip(registration["registered_conditions"], prior["conditions"], strict=True):
            assert condition == archived["condition"]
            phase = condition["phase_rad"]
            centers = actor_at(clocks+wait, phase)
            motion = geometry.clearance(poses, centers, actor)
            hold = geometry.clearance(stationary, actor_at(stationary_time, phase), actor)
            components = {"hold_m": float(hold.min())-.002, "moving_m": float(motion[:-stop].min())-.002,
                          "tail_m": float(motion[-stop:].min())-.002}
            expected = archived["fixed_wait_screens"][wait]
            assert expected["wait_s"] == wait
            for key, actual in [(k, components[k]) for k in components]:
                prior_name = {"hold_m": "hold_lower_m", "moving_m": "motion_lower_m",
                              "tail_m": "stop_lower_m"}[key]
                crosscheck = max(crosscheck, abs(actual-expected[prior_name]))
            lower = min(components["hold_m"]-speed*DT/2., components["moving_m"], components["tail_m"])
            bounds[condition["id"]] = {**components, "timing_robust_lower_m": lower-speed*PERTURBATION}
        grid.append({"wait_s": wait, "conditions": bounds,
                     "worst_lower_m": min(row["timing_robust_lower_m"] for row in bounds.values())})
    assert crosscheck <= 1e-10
    selected = max(grid, key=lambda row: (row["worst_lower_m"], -row["wait_s"]))
    with (OUT/"drive/RESULT.json").open("x") as stream:
        json.dump({"chosen_common_delay": selected, "timing_perturbation_seconds": PERTURBATION,
                   "forecast_floor_m": FLOOR, "eligible_for_prospective_reference_planning":
                   selected["worst_lower_m"] >= FLOOR, "v2515_record_reconstruction_error_m": crosscheck,
                   "grid": grid, "new_formal_outcomes": 0, "new_physical_steps": 0},
                  stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
