"""Search for periodic actor witnesses sharing the complete clean lidar prefix."""
import gzip
import hashlib
from itertools import product
import json
import math
import os

import numpy as np

from dispatch import EXP, OUT, PARENT, ROOT, load


NATIVE = 3750
PULSE = 3400
STOP = 2200
PADDING = 2e-7
FREQUENCIES = np.linspace(.055, .075, 9)
DIRECTIONS = tuple(direction for direction in product((-1, 0, 1), repeat=3) if any(direction))
FRACTIONS = (.125, .375, .625, .875)


def first_returns(points, known, x, ys, radius, sentinel):
    center = np.column_stack((np.full(len(ys), x), ys)).astype(np.float32)
    hits = np.sum((points-center[:, None, None, :])**2, axis=3) <= float(np.float32(radius))**2
    return np.minimum(known, np.where(hits.any(axis=2), hits.argmax(axis=2), sentinel))


def same_bin_intervals(points, known, original, x, ys, radius, sentinel):
    """Keep the connected y interval containing the original center at each frame."""
    radius = float(np.float32(radius))
    cross = radius**2 - (points[..., 0]-float(np.float32(x)))**2
    span = np.sqrt(np.maximum(cross, 0.))
    low, high = points[..., 1]-span, points[..., 1]+span
    true_y = ys[:, None, None].astype(np.float32).astype(float)
    earlier = (np.arange(sentinel) < original[..., None]) & (cross >= 0.)
    on_left = earlier & (high <= true_y+PADDING)
    on_right = earlier & (low >= true_y-PADDING)
    assert not np.any(earlier & ~(on_left | on_right))
    lowest = np.max(np.where(on_left, high+PADDING, -np.inf), axis=(1, 2))
    highest = np.min(np.where(on_right, low-PADDING, np.inf), axis=(1, 2))
    actor_first = original < known
    which = np.minimum(original, sentinel-1)[..., None]
    hit_low = np.take_along_axis(low, which, axis=2)[..., 0]
    hit_high = np.take_along_axis(high, which, axis=2)[..., 0]
    lowest = np.maximum(lowest, np.max(np.where(actor_first, hit_low+PADDING, -np.inf), axis=1))
    highest = np.minimum(highest, np.min(np.where(actor_first, hit_high-PADDING, np.inf), axis=1))
    return lowest, highest


def design(time, w):
    t = time*w
    return np.column_stack((np.ones_like(t), np.cos(t), np.sin(t)))


def line_interval(central, slope, lower, upper):
    moving = np.abs(slope) > 1e-10
    if np.any((central[~moving] < lower[~moving]) | (central[~moving] > upper[~moving])):
        return None
    a = (lower[moving]-central[moving])/slope[moving]
    b = (upper[moving]-central[moving])/slope[moving]
    lo, hi = max(0., float(np.minimum(a, b).max())), float(np.maximum(a, b).min())
    return (lo, hi) if lo < hi and math.isfinite(hi) else None


def candidates(time, future, truth_y, lower, upper, evaluator, pose, actor):
    start, end = actor["anchor_xy"][1]-actor["amplitude_m"], actor["anchor_xy"][1]+actor["amplitude_m"]
    indexes = np.array([0, len(time)//2, len(time)-1])
    results = []
    for w in FREQUENCIES:
        samples, query = design(time, w), design(future, w)
        fit = samples[indexes]
        origin = np.linalg.solve(fit, truth_y[indexes])
        proposed = np.linalg.solve(fit, np.asarray(DIRECTIONS, dtype=float).T).T
        for direction in proposed:
            interval = line_interval(samples @ origin, samples @ direction, lower, upper)
            if interval is None:
                continue
            for scale in FRACTIONS:
                step = interval[0]+scale*(interval[1]-interval[0])
                param = origin+step*direction
                amp = np.linalg.norm(param[1:])
                if amp*w > .08 or amp*w*w > .005 or param[0]-amp < start or param[0]+amp > end:
                    continue
                future_xy = np.column_stack((np.full(len(future), actor["anchor_xy"][0]), query @ param))
                lower_m = evaluator.actual_clearance(pose, future_xy, actor["radius_m"])
                results.append((lower_m, float(w), param))
    return sorted(results, key=lambda row: row[0])


def test(run, ray, exact, evaluator, source, arm):
    drive = PARENT / arm / "visible_crossing_A/PEEK/drive"
    vehicle = drive / "vehicle"
    read = run.ref.read
    setup = read(vehicle / "SETUP.json")
    actor, known = setup["actor"], setup["known"]
    assert actor["axis_xy"] == [0., 1.] and actor["radius_m"] == ray.RADIUS
    x = actor["anchor_xy"][0]
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)[:NATIVE//5+1]
    known_geometry = [ray.geometry(f, known["known_rectangles"], known["known_circles"]) for f in scans]
    points, static = (np.stack(values) for values in zip(*known_geometry, strict=True))
    times = np.array([f["time"] for f in scans])
    truth_y = exact.actor_at(actor, times)[:, 1]
    observed = np.asarray([f["raw_lidar"] for f in scans])*3.
    original = first_returns(points, static, x, truth_y, ray.RADIUS, ray.SENTINEL)
    assert float(np.max(abs(ray.GRID[original]-observed))) <= 2e-7
    lower, upper = same_bin_intervals(points, static, original, x, truth_y, ray.RADIUS, ray.SENTINEL)
    assert np.all(lower <= upper)

    allocator = exact.exact_adapter(run.ref, setup)
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        commands = read(vehicle / "BODY_COMMANDS.json")
        ctrl = trace["ctrl"][:, setup["actuator_ids"]]
        for index, body in enumerate(commands[:NATIVE]):
            assert np.array_equal(allocator.compute(*body[1:]), ctrl[index])
        origin = run.ref.origin_module.physical_origin(trace["qpos"][NATIVE-1], trace["qvel"][NATIVE-1], allocator)
    model = run.online.branch.screen
    states, controls, legal = model.predict(setup, origin, PULSE)
    reference = next(row for row in source["cases"] if row["arm"] == arm)
    root = next(row for row in reference["rows"] if row["native_tick"] == NATIVE)
    prior = next(row for row in root["actions"] if row["pulse_native"] == PULSE)
    assert legal and len(states) == PULSE+STOP+1
    assert model.digest(states) == prior["broad"]["rollout_state_sha256"]
    assert model.digest(controls) == prior["broad"]["rollout_ctrl_sha256"]
    query = times[-1]+.01*np.arange(len(states))
    true_m = evaluator.actual_clearance(states, exact.actor_at(actor, query), ray.RADIUS)
    assert true_m == prior["evaluator_actor_floor_m"]
    options = candidates(times-times[-1], query-times[-1], truth_y, lower, upper, evaluator, states, actor)
    witnesses = []
    for clearance, w, param in options[:12]:
        observed_y = design(times-times[-1], w) @ param
        check = first_returns(points, static, x, observed_y, ray.RADIUS, ray.SENTINEL)
        if np.array_equal(check, original) and np.max(abs(observed_y-truth_y)) > 1e-8:
            witnesses.append({"frequency_rad_s": w, "coefficients_at_root": param.tolist(),
                              "full_action_actor_clearance_m": clearance,
                              "maximum_past_position_change_m": float(np.max(abs(observed_y-truth_y)))})
    return {"arm": arm, "native_tick": NATIVE, "same_clean_frames_checked": len(scans), "rays_per_frame": 32,
            "tested_frequency_count": len(FREQUENCIES), "contractual_options": len(options),
            "verified_alternatives": witnesses, "actual_actor_evaluator_clearance_m": true_m,
            "static_clearance_m": prior["broad"]["static_m"], "floor_m": prior["broad"]["floor_m"]}


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    readback = json.loads((OUT / "SOURCE_READBACK.json").read_text())["files"]
    assert all(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha for path, sha in readback.items())
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    run = load(EXP / "v2390_dense_causal_prospective/run.py")
    ray = load(EXP / "v2424_exact_ray_observation_support/rays.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    evaluator = load(EXP / "v2414_a_observation_first_dense/screen.py")
    prior = base.read(ROOT / "runs/v2427_a_late_measurement_comparison/drive/RESULT.json")
    with base.locks():
        results = [test(run, ray, exact, evaluator, prior, arm) for arm in ("stationary", "active")]
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"cases": results, "evaluator_only": True, "new_physical_steps": 0, "new_formal_tasks": 0},
                  stream, allow_nan=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
