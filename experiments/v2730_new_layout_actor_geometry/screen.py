"""Check each fixed actor and the registered hold grid on measured poses."""
import hashlib
import json
import math
import os

import numpy as np

from dispatch import EXP, OUT, REGISTRATION, ROOT, load


DT = .01


def read(path):
    return json.loads(path.read_bytes())


def sweep_bounds(centers, known, radius, spacing):
    distance = 5. - np.max(np.abs(centers), axis=1)
    for x, y, hx, hy in known["known_rectangles"]:
        gap = np.maximum(np.abs(centers - [x, y]) - [hx, hy], 0.)
        distance = np.minimum(distance, np.linalg.norm(gap, axis=1))
    for x, y, extent in known["known_circles"]:
        distance = np.minimum(distance, np.linalg.norm(centers - [x, y], axis=1) - extent)
    junction = np.linalg.norm(np.maximum(np.abs(centers) - .8, 0.), axis=1)
    return float(distance.min()) - radius - spacing / 2, float(junction.min()) - radius - spacing / 2


def evaluate(case, registration, folder, clearance):
    actor = {**registration["actor"], "anchor_xy": case["anchor_xy"], "axis_xy": case["axis_xy"]}
    center, axis = map(np.asarray, (actor["anchor_xy"], actor["axis_xy"]))
    assert np.array_equal(np.unique(axis), [0., 1.])
    setup = read(folder / "SETUP.json")
    assert setup["known"]["layout_id"] == case["layout"] and not setup["dynamic"] and setup["dt"] == DT
    with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        folder / "INITIAL_STATE.npz", allow_pickle=False
    ) as initial:
        q = trace["qpos"]
        state = initial["state"]
        poses = np.vstack((state[1:1 + q.shape[1]], q))
        clock = np.r_[state[0], trace["time"]]
    assert np.allclose(clock, np.arange(len(clock)) * DT, atol=1e-10, rtol=0.)
    stop = registration["stop_native"]
    assert len(poses) > stop + 1
    sweep = np.linspace(-actor["amplitude_m"], actor["amplitude_m"], 2201)
    bounds = sweep_bounds(center + sweep[:, None] * axis, setup["known"], actor["radius_m"], sweep[1] - sweep[0])

    speed = max(actor["maximum_speed_m_s"], math.nextafter(actor["amplitude_m"] * actor["omega_rad_s"], math.inf))
    w, x, y, z = poses[:, 3:7].T
    yaw = np.unwrap(np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))
    footprint_shift = np.linalg.norm(np.diff(poses[:, :2], axis=0), axis=1) + math.hypot(.44, .375) * np.abs(np.diff(yaw))
    padding = registration["reserve_m"] + speed * (registration["timing_uncertainty_s"] + DT / 2)
    movement_padding = padding + float(footprint_shift.max()) / 2
    first, last = registration["departure_delay_seconds"]
    hold_clock = np.arange(last * 100 + 1) * DT
    stationary = np.broadcast_to(poses[0], (len(hold_clock), poses.shape[1]))
    phases = [{**phase, "seed": case["seed"]} for phase in registration["phases"]]
    details = {}
    floor = registration["forecast_floor_m"]
    for phase in phases:
        angle = phase["phase_rad"]
        omega = actor["omega_rad_s"]
        amplitude = actor["amplitude_m"]
        holding = center + (amplitude * np.sin(omega * hold_clock + angle))[:, None] * axis
        hold_min = np.minimum.accumulate(clearance(stationary, holding, actor)) - padding
        rows = []
        for seconds in range(first, last + 1):
            positions = center + (amplitude * np.sin(omega * (clock + seconds) + angle))[:, None] * axis
            margins = clearance(poses, positions, actor) - movement_padding
            hold, moving, brake = float(hold_min[seconds * 100]), float(margins[:-stop].min()), float(margins[-stop - 1:].min())
            rows.append({"delay_s": seconds, "initial_hold_m": hold, "motion_m": moving, "full_stop_m": brake,
                         "lower_m": min(hold, moving, brake)})
        details[phase["key"]] = rows
    witnesses = {key: next((row for row in rows if row["lower_m"] >= floor), None) for key, rows in details.items()}
    common = next((seconds for seconds in range(first, last + 1)
                   if all(rows[seconds - first]["lower_m"] >= floor for rows in details.values())), None)
    initial_distance = float(np.linalg.norm(poses[0, :2] - center))
    geometry = min(bounds) >= registration["physical_floor_m"] and 1.2 < initial_distance < 3.
    status = ("sweep_refused" if not geometry else
              "phase_witness_missing" if any(row is None for row in witnesses.values()) else "geometry_admitted")
    return {"status": status, "actor": actor, "phases": phases, "actor_sweep_static_lower_m": bounds[0],
            "actor_sweep_junction_lower_m": bounds[1], "initial_actor_center_distance_m": initial_distance,
            "movement_padding_m": movement_padding, "earliest_common_delay_s": common,
            "earliest_individual_delays": witnesses, "all_delays": details}


def main():
    assert os.sched_getaffinity(0) == {4}
    for name, digest in read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    registration = read(REGISTRATION)
    entries = read(OUT / "REFERENCES.json")
    clearance = load(EXP / "v2370_b_phase_reference_geometry/screen.py").clearance
    cases = {}
    for case in registration["cases"]:
        key = case["layout"]
        entry = entries[key]
        if entry["classification"] != "strict_arrival":
            cases[key] = {"status": "unexecuted", "static_reference": entry["classification"]}
            continue
        cases[key] = evaluate(case, registration, ROOT / entry["vehicle"], clearance)
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"cases": cases, "new_physical_steps": 0, "new_formal_assignments": 0}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
