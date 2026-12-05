"""Separate causal observation and action timing at both original A starts."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2414_a_observation_first_dense"
SOURCES = {
    "v2356_crossing_a_visible_reference": "v2357_crossing_a_paired_commitment",
    "v2362_crossing_a_second_visible_reference": "v2363_crossing_a_second_paired_commitment",
}
CASE = "visible_crossing_A"
TICKS = tuple(range(0, 3001, 250))
PULSES = (3000, 3400, 3800, 4200)
STOP = 2200


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def actor_coverage(lo, hi, truth):
    error = np.min(np.max(np.maximum(lo-truth[:, None, :], truth[:, None, :]-hi), axis=2), axis=1)
    return max(0., float(error.max()))


def actual_clearance(poses, truth, radius):
    delta = truth - poses[:, :2]
    c, s = np.cos(poses[:, 2]), np.sin(poses[:, 2])
    separation = abs(np.column_stack((c*delta[:, 0]+s*delta[:, 1], -s*delta[:, 0]+c*delta[:, 1]))) - [.44, .375]
    return float((np.linalg.norm(np.maximum(separation, 0.), axis=1)
                  + np.minimum(separation.max(axis=1), 0.) - radius).min()-.002)


def certificate(run, exact, gate, origin, stamp, pulse, task, actor):
    run.online.branch.PULSE = pulse
    broad, poses, lo, hi = run.base_certificate(gate, origin, stamp)
    assert len(poses) == pulse+STOP+1 and broad["stop_native"] == STOP
    times = stamp+.01*np.arange(len(poses))
    truth = exact.actor_at(actor, times)
    visibility = [row for row in gate.history if row[0] >= stamp-40.]
    result = {"pulse_native": pulse, "broad": broad, "history_count": len(visibility),
              "evaluator_actor_floor_m": actual_clearance(poses, truth, actor["radius_m"]),
              "broad_coverage_excess_m": actor_coverage(lo, hi, truth)}
    distance = math.dist(poses[-1, :2], task["goal_xy"])
    angle = abs(math.remainder(float(poses[-1, 2])-task["goal_yaw"], math.tau))
    endpoint = distance <= .45 and angle <= .15
    result.update(terminal_distance_m=distance, terminal_heading_error_rad=angle,
                  predicted_endpoint=endpoint, broad_goal_admitted=bool(broad["admitted"] and endpoint))
    if pulse and len(visibility) >= 3:
        bounded = run.refined.bounds(visibility, times)
        if bounded is not None:
            low, high = lo.min(axis=1), hi.max(axis=1)
            low[:, 1] = np.maximum(low[:, 1], bounded[0])
            high[:, 1] = np.minimum(high[:, 1], bounded[1])
            if np.all(low <= high):
                low, high = low[:, None, :], high[:, None, :]
                geo = run.online.branch.screen
                lower = float(geo.GEOMETRY.dynamic_lower(geo.motion_tracker, gate.footprint,
                                                        poses[:, :3], low, high).min()-.002)
                result["dense"] = {"actor_lower_m": lower, "coverage_excess_m": actor_coverage(low, high, truth),
                                   "goal_admitted": bool(broad["legal_and_settled"] and endpoint and
                                                         min(lower,broad["static_m"]) >= broad["floor_m"])}
    return result


def study(run, exact, source):
    root = RUNS / source
    scope = root / CASE / "REFERENCE/drive"
    vehicle = scope / "vehicle"
    setup = run.ref.read(vehicle / "SETUP.json")
    task = run.ref.read(root / "TASKS.json")["tasks"][CASE]
    assert run.ref.read(scope / "RESULT.json")["development_pose_arrival"]
    assert run.ref.read(scope / "ACTOR_AUDIT.json")["oracle_wait_ticks"] == TICKS[-1]
    invariant = ("REPLAY", "INDEPENDENT_AUDIT", "ACTOR_AUDIT")
    assert all(run.ref.read(scope / f"{name}.json")["passed"] for name in invariant)
    actor = setup["actor"]
    run.entry.OUT = RUNS / SOURCES[source]
    gate = run.Gate(setup)
    actuator = exact.exact_adapter(run.ref, setup)
    commands = run.ref.read(vehicle / "BODY_COMMANDS.json")
    assert all(command[1:3] == [0.,0.] for command in commands[:TICKS[-1]])
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    roots, index, covered_until = [], 0, 0
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        vehicle / "INITIAL_STATE.npz", allow_pickle=False,
    ) as reset:
        q, v = trace["qpos"], trace["qvel"]
        ctrls = trace["ctrl"][:, setup["actuator_ids"]]
        initial = reset["state"]
        assert np.max(abs(exact.actor_at(actor, trace["time"])-trace["mocap_pos"][:,0,:2])) <= 1e-7
        for scan in scans:
            tick = scan["native_tick"]
            if tick > TICKS[-1]:
                break
            gate.observe(scan)
            if tick not in TICKS:
                continue
            while index < tick:
                assert np.array_equal(actuator.compute(*commands[index][1:]), ctrls[index]), index
                index += 1
            if gate.estimate is None:
                roots.append({"native_tick": tick, "admission": "track_unavailable"})
                continue
            nq, nv = q.shape[1], v.shape[1]
            pose, vel = (q[tick-1], v[tick-1]) if tick else (initial[1:1+nq], initial[1+nq:1+nq+nv])
            origin = run.ref.origin_module.physical_origin(pose, vel, actuator)
            stamp = scan["time"]
            hold = certificate(run, exact, gate, origin, stamp, 0, task, actor)
            continuous = tick <= covered_until and hold["broad"]["admitted"] and hold["broad_coverage_excess_m"] <= 1e-7
            if continuous:
                covered_until = tick+STOP
            archive = [certificate(run, exact, gate, origin, stamp, p, task, actor) for p in PULSES]
            for item in archive:
                item["evaluator_ticks_beyond_archived_native"] = max(0, tick+item["pulse_native"]+STOP-len(q))
            roots.append({"native_tick": tick, "continuously_covered_hold": continuous,
                          "hold": hold, "forward_actions": archive})
    assert [row["native_tick"] for row in roots] == list(TICKS)
    first = {}
    for scheme in ("broad", "dense"):
        cells = []
        for row in roots:
            if not row.get("continuously_covered_hold"):
                continue
            for item in row["forward_actions"]:
                broad = scheme == "broad" and item["broad_goal_admitted"] and item["broad_coverage_excess_m"] <= 1e-7
                dense = scheme == "dense" and item.get("dense",{}).get("goal_admitted") and item["dense"]["coverage_excess_m"] <= 1e-7
                if broad or dense:
                    cells.append((row["native_tick"],item["pulse_native"]))
        first[scheme] = {"first": cells[0] if cells else None, "count": len(cells)}
    return {"case": source, "roots": roots, "eligible_saved_departures": first}


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    sources = json.loads((OUT / "SOURCE_READBACK.json").read_text())["files"]
    assert all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest()==sha for name,sha in sources.items())
    run = load(EXP / "v2390_dense_causal_prospective/run.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    with (RUNS / "v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        RUNS / "v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        results = [study(run, exact, source) for source in SOURCES]
    with (OUT / "drive/RESULT.json").open("x") as out:
        json.dump({"cases": results,"new_physical_steps":0,"new_formal_tasks":0},out,allow_nan=False,indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
