"""Reproduce the fixed V2283 refusal and replay only its recorded prefix."""
import argparse
import fcntl
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
V2283 = ROOT / "runs/v2283_rpp_parameter_binding"
PREFIX = V2283 / "drive"
VEHICLE = PREFIX / "vehicle"
OUT = ROOT / "runs/v2284_rpp_refusal_analysis"
sys.path.insert(0, str(ROOT / "experiments/v2282_paired_long_horizon"))
import route_pilot as pilot


def body(q, qvel):
    yaw = math.atan2(2 * (q[3] * q[6] + q[4] * q[5]), 1 - 2 * (q[5]**2 + q[6]**2))
    speed = float(qvel[0] * math.cos(yaw) + qvel[1] * math.sin(yaw))
    return [float(q[0]), float(q[1]), yaw, speed, float(qvel[5])]


def frame_call(solver, body_state, scan, goal, saved=None):
    digest = solver.frontend_digest({"body": body_state, "scan": scan})
    tick = scan["native_tick"]
    grid = solver.frontend.build({
        "schema": "PHASE_CURRENT_SOLVER_INPUT_V1", "method": "RPP",
        "run_id": "saved-v2283-refusal", "native_tick": tick, "sim_time": scan["time"],
        "body": body_state, "scan": scan, "steering": [], "controller_memory": {},
        "goal_xy": goal, "public_route": solver.path[:, :2].tolist(),
        "measurement_source_packet_sha256": digest, "motion_class_prior_only": True,
        "physical_authority": False,
    })
    pose = np.ascontiguousarray(grid["rear_pose_speed"], dtype=np.float64)
    cells = np.ascontiguousarray(grid["cells"], dtype=np.uint8)
    footprint = np.ascontiguousarray(grid["footprint_xy"], dtype=np.float64)
    grid_sha = hashlib.sha256(cells.tobytes()).hexdigest()
    if saved:
        assert (digest, grid_sha, pose.tolist()) == (
            saved["receipt_sha256"], saved["costmap_sha256"], saved["rear_pose"]
        )
    command = np.full(2, np.nan)
    code = solver.lib.phase_rpp_solve(
        solver.handle, tick, pose.ctypes.data_as(solver.double),
        solver.path.ctypes.data_as(solver.double), len(solver.path),
        cells.ctypes.data_as(solver.byte), grid["width"], grid["height"],
        grid["resolution"], *grid["origin"], footprint.ctypes.data_as(solver.double),
        len(footprint), command.ctypes.data_as(solver.double),
    )
    if saved:
        assert code == 0 and np.allclose(command, saved["command"], atol=1e-12, rtol=0)
    return {"status": code, "error": solver.error() if code else None,
            "command": command.tolist() if code == 0 else None, "costmap_sha256": grid_sha,
            "marked_cells": grid["scan_marked_cells"]}


def audit_solver():
    with (PREFIX / "REPLIES.jsonl").open() as stream:
        accepted = [json.loads(line) for line in stream]
    with gzip.open(VEHICLE / "SENSORS.json.gz", "rt") as stream:
        sensor = json.load(stream)[-1]
    refusal = json.loads((PREFIX / "FAILURE.json").read_text())
    origin_tick = refusal["actual_native"]
    assert origin_tick == 240 and sensor["native_tick"] == origin_tick == len(accepted) * 5
    scan = {key: sensor[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")}
    with np.load(VEHICLE / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        state = body(trace["qpos"][-1], trace["qvel"][-1])
        assert trace["time"][-1] == scan["time"]
    assert state[:2] == scan["xy"]
    assert float(np.float32(state[2])) == scan["yaw"]
    route = json.loads((pilot.OUT / "PUBLIC_ROUTE.json").read_text())
    goal = pilot.task_definition()["goal_xy"]
    pilot.BRIDGE = V2283 / "libphase_rpp_sync_registered.so"
    assert pilot.sha(pilot.BRIDGE) == json.loads((V2283/"BUILD_RESULT.json").read_text())["binary_sha256"]

    alternatives = {
        "measured": scan["ranges"],
        "map_only": [3.0] * 32,
        "raw_simulator_offline_only": [min(3.0, 3 * value) for value in sensor["raw_lidar"]],
    }
    results = {}
    for label, ranges in alternatives.items():
        solver = pilot.Solver(route["path"])
        try:
            for row in accepted:
                frame_call(solver, row["body"], row["scan"], goal, saved=row)
            results[label] = frame_call(solver, state, dict(scan, ranges=ranges), goal)
        finally:
            solver.close()
    assert results["measured"]["status"] != 0
    assert results["measured"]["error"] in refusal["error"]
    return {"tick": origin_tick, "actual_accepted_prefix_replies_verified": len(accepted),
            "reconstructed_failed_request": {"body": state, "scan": scan},
            "variants": results, "physics_steps": 0, "counterfactuals_offline_only": True}


def replay():
    import mujoco as mj

    assets = ROOT / "experiments/v855_renewal_worker"
    sys.path[:0] = [str(assets), str(ROOT / "runtime/mk-mini/experiments/phase_rpccr_p0b76_online_gate_v1")]
    from dynamic_contact import GeometryCatalog
    from dynamic_scene import Motion

    setup = json.loads((VEHICLE / "SETUP.json").read_text())
    assert pilot.sha(VEHICLE / "scene_model.mjb") == setup["model_sha256"]
    model = mj.MjModel.from_binary_path(str(VEHICLE / "scene_model.mjb"))
    data = mj.MjData(model)
    state_spec = mj.mjtState.mjSTATE_INTEGRATION
    with np.load(VEHICLE / "INITIAL_STATE.npz", allow_pickle=False) as saved:
        mj.mj_setState(model, data, saved["state"], state_spec)
    mj.mj_forward(model, data)
    motion = Motion(setup["actor"])
    catalog = GeometryCatalog(model, mj, VEHICLE / "PATCHED_ASSEMBLY.xml")
    with gzip.open(VEHICLE / "CONTACTS.json.gz", "rt") as stream:
        saved_contacts = json.load(stream)
    errors = {name: 0.0 for name in ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat", "time")}
    mismatches = 0
    with np.load(VEHICLE / "NATIVE_TRACE.npz", allow_pickle=False) as source:
        rows = {name: source[name] for name in source.files}
    n = len(rows["time"])
    assert n == 240 and len(saved_contacts) == n + 1
    for i in range(n):
        data.ctrl[:] = rows["ctrl"][i]
        mj.mj_step(model, data)
        motion.apply(model, data)
        mj.mj_kinematics(model, data)
        mj.mj_collision(model, data)
        for name in errors:
            diff = np.abs(getattr(data, name) - rows[name][i])
            errors[name] = max(errors[name], float(np.max(diff, initial=0.0)))
        contacts = [catalog.classify(c, i + 1, (i + 1) // 8, float(data.time)) for c in data.contact]
        actual = [(c["geom1_id"], c["geom2_id"], c["contact_type"], c["contact_distance"])
                  for c in contacts]
        saved = saved_contacts[i+1]
        if len(actual) != len(saved) or any(
            a[:3] != tuple(b[:3]) or abs(a[3] - b[3]) > 1e-8 for a, b in zip(actual, saved)
        ):
            mismatches += 1
    bad = {"robot_obstacle_contact", "robot_obstacle_penetration", "unknown_contact", "robot_self_contact"}
    return {"recorded_steps": n, "replayed_steps": n, "state_control_errors": errors,
            "contact_mismatched_ticks": mismatches,
            "bad_contact_records": sum(row[2] in bad for tick in saved_contacts for row in tick),
            "minimum_recorded_clearance_m": float(np.min(rows["clearance"])),
            "goal_distance_m": math.dist(rows["qpos"][-1, :2], setup["case"]["goal_xy"]),
            "complete_stop": False, "complete_run_independent_audit": False,
            "passed": max(errors.values()) <= 1e-8 and mismatches == 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("replay", "solver"))
    stage = parser.parse_args().stage
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = replay() if stage == "replay" else audit_solver()
        with (OUT / f"{stage.upper()}.json").open("x") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
        print(json.dumps(result))
        return 0 if result.get("passed", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
