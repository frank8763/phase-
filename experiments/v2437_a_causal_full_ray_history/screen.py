"""Contract measured range history over an entire persistent x interval."""
import gzip
import hashlib
import json
import os

import numpy as np

from dispatch import EXP, OUT, PARENT, ROOT, load


ROOT_TICK = 3750
PULSE = 3400
STOP = 2200
PAD = 2e-5


def intersect(parts, bands):
    return [(lo, hi) for a, b in parts for c, d in bands
            if (lo := max(a, c)) <= (hi := min(b, d))]


def remove(parts, low, high):
    return [(a, b) for a, b in parts if b <= low or a >= high] + [
        piece for a, b in parts if b > low and a < high
        for piece in ((a, low), (high, b)) if piece[0] <= piece[1]
    ]


def merge(parts):
    union = []
    for low, high in sorted(parts):
        if union and low <= union[-1][1]:
            union[-1] = (union[-1][0], max(high, union[-1][1]))
        else:
            union.append((low, high))
    return union


def range_outer(ray, scan, known_map, x, prior):
    points, known = ray.geometry(scan, known_map["known_rectangles"], known_map["known_circles"])
    ranges = np.asarray(scan["ranges"])
    reliable = np.flatnonzero((ranges > .05) & (ranges < 3.-ray.NOISE-PAD))
    pts_x, pts_y = points[..., 0], points[..., 1]
    near = np.maximum(np.maximum(x[0]-pts_x, pts_x-x[1]), 0.)
    far = np.maximum(abs(pts_x-x[0]), abs(pts_x-x[1]))
    possible = (ray.RADIUS+PAD)**2-near**2
    certain = (ray.RADIUS-PAD)**2-far**2
    hit_span = np.sqrt(np.maximum(possible, 0.))
    miss_span = np.sqrt(np.maximum(certain, 0.))
    parts = [tuple(prior)]
    for idx in reliable:
        allowed = np.flatnonzero(abs(ray.GRID-ranges[idx]) <= ray.NOISE+PAD)
        if not len(allowed) or allowed[0] > known[idx]:
            return prior, "inconsistent_range"
        if known[idx] not in allowed:
            earlier = allowed[allowed < known[idx]]
            sites = earlier[possible[idx, earlier] >= 0.]
            bands = [(pts_y[idx, k] - hit_span[idx, k], pts_y[idx, k] + hit_span[idx, k])
                     for k in sites]
            parts = intersect(parts, merge(bands))
        for k in np.flatnonzero(certain[idx, :allowed[0]] > 0.):
            parts = remove(parts, pts_y[idx, k]-miss_span[idx, k], pts_y[idx, k]+miss_span[idx, k])
        if not parts or len(parts) > 256:
            return prior, "empty_or_capped"
    return [min(low for low, _ in parts), max(high for _, high in parts)], None


def test(run, ray, exact, audit, source, arm):
    run.entry.OUT = PARENT / arm
    vehicle = run.entry.OUT / "visible_crossing_A/PEEK/drive/vehicle"
    setup = run.ref.read(vehicle / "SETUP.json")
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)[:ROOT_TICK//5+1]
    assert [p["native_tick"] for p in scans] == list(range(0, ROOT_TICK+1, 5))
    gate = run.Gate(setup)
    priors = []
    for scan in scans:
        gate.observe(scan)
        if gate.estimate is None:
            priors.append([-5., 5.])
        else:
            cells = np.asarray(gate.estimate["outer_state_cells"])
            priors.append([float(cells[:, 0, 1].min()), float(cells[:, 1, 1].max())])
    cells = np.asarray(gate.estimate["outer_state_cells"])
    x = [float(cells[:, 0, 0].min()), float(cells[:, 1, 0].max())]
    prior = next(row for row in source["cases"] if row["arm"] == arm)
    root = next(row for row in prior["rows"] if row["native_tick"] == ROOT_TICK)
    old = next(row for row in root["actions"] if row["pulse_native"] == PULSE)
    assert x == [root["observed_xy_outer"][0][0], root["observed_xy_outer"][1][0]]
    history = [range_outer(ray, scan, setup["known"], x, bounds) for scan, bounds in zip(scans, priors, strict=True)]
    intervals = [(scan["time"], low, high) for scan, ((low, high), _) in zip(scans, history, strict=True)]
    time, low, high = np.asarray(intervals).T
    # Truth is used below only to audit coverage after the noisy intervals exist.
    actor = setup["actor"]
    measured = exact.actor_at(actor, time)
    excess = max(0., float(np.maximum(low-measured[:, 1], measured[:, 1]-high).max()))
    assert excess <= 1e-7 and x[0]-1e-7 <= actor["anchor_xy"][0] <= x[1]+1e-7
    allocator = exact.exact_adapter(run.ref, setup)
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        commands = run.ref.read(vehicle / "BODY_COMMANDS.json")
        ctrl = trace["ctrl"][:, setup["actuator_ids"]]
        for i, command in enumerate(commands[:ROOT_TICK]):
            assert np.array_equal(allocator.compute(*command[1:]), ctrl[i]), i
        origin = run.ref.origin_module.physical_origin(trace["qpos"][ROOT_TICK-1], trace["qvel"][ROOT_TICK-1], allocator)
    run.online.branch.PULSE = PULSE
    proof, poses, broad_lo, broad_hi = run.base_certificate(gate, origin, time[-1])
    assert len(poses) == PULSE+STOP+1 and proof == old["broad"]
    future = time[-1]+.01*np.arange(len(poses))
    truth = exact.actor_at(actor, future)
    predictions = {}
    for label, interval in (("every_tenth", intervals[::10]), ("all_frames", intervals)):
        bound = run.refined.bounds(interval, future)
        predictions[label] = {"frames": len(interval), "causal_bound_available": False}
        if bound is None:
            continue
        lo, hi = broad_lo.min(axis=1), broad_hi.max(axis=1)
        lo[:, 1], hi[:, 1] = np.maximum(lo[:, 1], bound[0]), np.minimum(hi[:, 1], bound[1])
        if np.any(lo > hi):
            continue
        lo, hi = lo[:, None], hi[:, None]
        outside = audit.actor_coverage(lo, hi, truth)
        assert outside <= 1e-7
        geo = run.online.branch.screen
        clearance = float(geo.GEOMETRY.dynamic_lower(geo.motion_tracker, gate.footprint,
                                                     poses[:, :3], lo, hi).min()-.002)
        predictions[label].update(causal_bound_available=True, actor_clearance_m=clearance,
                                  actor_coverage_excess_m=outside, maximum_y_width_m=float((hi-lo)[:, 0, 1].max()),
                                  clears_original_gate=bool(proof["legal_and_settled"] and old["predicted_endpoint"]
                                      and min(clearance, proof["static_m"]) >= proof["floor_m"]))
    return {"arm": arm, "native_tick": ROOT_TICK, "processed_frames": len(scans), "fixed_x_interval": x,
            "track_y_contracted_frames": sum((b-a) < (u-l)-1e-9 for (_, a, b), (l, u) in zip(intervals, priors, strict=True)),
            "rays_unavailable_frames": sum(reason is not None for _, reason in history),
            "independent_history_coverage_excess_m": excess, "original_dense_actor_m": old["dense"]["actor_lower_m"],
            "static_m": proof["static_m"], "predictive_floor_m": proof["floor_m"], "history_forecasts": predictions,
            "noisy_y_intervals": intervals}


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    hashes = json.loads((OUT / "SOURCE_READBACK.json").read_text())["files"]
    assert all(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha for path, sha in hashes.items())
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    run = load(EXP / "v2390_dense_causal_prospective/run.py")
    ray = load(EXP / "v2424_exact_ray_observation_support/rays.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    audit = load(EXP / "v2414_a_observation_first_dense/screen.py")
    source = base.read(ROOT / "runs/v2427_a_late_measurement_comparison/drive/RESULT.json")
    with base.locks():
        rows = [test(run, ray, exact, audit, source, arm) for arm in ("stationary", "active")]
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"cases": rows, "new_physical_steps": 0, "new_formal_tasks": 0}, stream, allow_nan=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
