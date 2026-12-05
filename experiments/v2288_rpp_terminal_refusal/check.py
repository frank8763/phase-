"""Localize the V2286 stopped-frame refusal without new vehicle integration."""
import fcntl
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2288_rpp_terminal_refusal"
PILOT = ROOT / "runs/v2286_rpp_plan_retention"
sys.path.insert(0, str(ROOT / "experiments/v2284_rpp_refusal_analysis"))
from diagnose import body, frame_call, pilot

BINARY = PILOT / "libphase_rpp_sync_retained_plan.so"


def call(path, scan, state, goal):
    solver = pilot.Solver(path)
    try:
        return frame_call(solver, state, scan, goal)
    finally:
        solver.close()


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check()


def check():
    terminal = json.loads((PILOT / "drive/RESULT.json").read_text())
    assert terminal["terminal"] == "BOUNDED_BRAKE_REOBSERVE_EXHAUSTED"
    with (PILOT / "drive/DECISIONS.jsonl").open() as stream:
        decisions = [json.loads(line) for line in stream]
    final = decisions[-1]
    assert final["kind"] == "PREDICTED_COLLISION_BRAKE"
    tick = final["native_tick"]
    assert tick + 5 == terminal["normal_native"]
    saved = final["scan"]
    scan = {key: saved[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")}
    with np.load(PILOT / "drive/vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        state = body(trace["qpos"][tick - 1], trace["qvel"][tick - 1])
        assert trace["time"][tick - 1] == scan["time"]
    assert state[:2] == scan["xy"]
    route = np.asarray(json.loads((pilot.OUT / "PUBLIC_ROUTE.json").read_text())["path"])
    rear = np.asarray(state[:2]) - 0.3 * np.asarray([np.cos(state[2]), np.sin(state[2])])
    distance = np.linalg.norm(route[:, :2] - rear, axis=1)
    current = int(np.argmin(distance))
    arclength = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(route[:, :2], axis=0), axis=1))]
    assert arclength[current] > 3.0 and distance[current] < 0.2
    start = max(0, int(np.searchsorted(arclength, arclength[current] - 0.25)))
    pilot.BRIDGE = BINARY
    goal = pilot.task_definition()["goal_xy"]
    raw = dict(scan, ranges=[min(3.0, 3 * value) for value in saved["raw_lidar"]])
    empty = dict(scan, ranges=[3.0] * 32)
    variants = {}
    for route_label, waypoint_path in (("full", route), ("nearby_suffix", route[start:])):
        for scan_label, observations in (("measured", scan), ("raw_offline", raw),
                                         ("map_only_offline", empty)):
            response = call(waypoint_path, observations, state, goal)
            del response["marked_cells"]
            variants[f"{route_label}_{scan_label}"] = response
    assert variants["full_measured"]["error"] in final["error"]
    proof = {"physics_steps": 0, "tick": tick, "nearby_route_arc_m": float(arclength[current]),
             "reference_distance_m": float(distance[current]), "suffix_start": start,
             "solver_binary_sha256": pilot.sha(BINARY), "variants": variants}
    with (OUT / "RESULT.json").open("x") as stream:
        json.dump(proof, stream, indent=2, allow_nan=False)
    print(json.dumps(proof))


if __name__ == "__main__":
    main()
