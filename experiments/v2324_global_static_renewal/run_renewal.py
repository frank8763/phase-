"""Repeat the original global task with bounded replan from measured stops."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2324_global_static_renewal"
PARENT = ROOT / "runs/v2323_global_static_pair"
METHOD = "RP-CCR-RENEWAL"
KEY = "west_east_full"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


global_run = load("phase_global_run", ROOT / "experiments/v2323_global_static_pair/run.py")
paired, drive = global_run.paired, global_run.drive
sys.path.insert(0, str(ROOT / "experiments/v2296_rpccr_pose_goal"))
import rpccr_pose


def predict_stop(setup, packet, proposal):
    public = rpccr_pose.public_setup(setup)
    states, _, commands, memory = rpccr_pose.predict(public, packet, proposal["actions"], tail=False)
    assert np.array_equal(states, np.asarray(proposal["state_path"]))
    legal = np.isfinite(commands).all() and all(
        0 <= v <= .1 and abs(w) <= v/1.32 + 1e-12 for v, w, _ in commands)
    p = rpccr_pose.PARAMETERS
    parameters = np.array([p["gain_a"], p["steering_rate_b"], *p["steering_discrete"],
                           *p["speed_discrete"], *p["lateral_discrete"], p["curvature_speed_coefficient"]])
    known = public["known"]
    rectangles = np.ascontiguousarray(known["known_rectangles"], dtype=float)
    circles = np.ascontiguousarray(known["known_circles"], dtype=float)
    lower = rpccr_pose.library().stop_lower(
        np.ascontiguousarray(states[-1]), np.ascontiguousarray(memory[-1]),
        np.ascontiguousarray(public["limits"], dtype=float),
        np.ascontiguousarray(public["slew_per_second"], dtype=float),
        parameters, rectangles, len(rectangles), circles, len(circles), 2200)
    return bool(legal), float(lower)


def install_solver(task):
    class Renewal(drive.RPCCR):
        def __init__(self, definition, vehicle, output):
            super().__init__(definition, vehicle, output)
            self.adapter.allow_replan = True
            self.adapter.max_replans = 5

            def construct(setup, packet, source, goal, **budget):
                proposal = rpccr_pose.construct(setup, packet, source, goal,
                                               goal_yaw=task["goal_yaw"], **budget)
                row = {
                    "origin_native": packet["native_tick"], "origin_body": packet["body"],
                    "planner_status": proposal["status"], "analytical_native": proposal.get("analytical_native"),
                    "goal_source": proposal.get("functional_goal_source", False),
                    "predicted_yaw_error_rad": proposal.get("predicted_terminal_yaw_error_rad"),
                    "wall_s": proposal.get("search_wall_s"), "expanded": proposal.get("expanded"),
                }
                if proposal["passed"]:
                    legal, lower = predict_stop(setup, packet, proposal)
                    row.update(forward_domain=legal, stop_2200_lower_m=lower,
                               retained_stop=lower >= rpccr_pose.REQUIRED,
                               predicted_raw_minimum_m=proposal["minimum_raw_m"],
                               profile=proposal["actions"], checks=proposal["checks"])
                    proposal["passed"] = legal and lower >= rpccr_pose.REQUIRED
                    if not proposal["passed"]:
                        proposal["status"] = "RENEWAL_ORIGINAL_DOMAIN_OR_2200_BACKUP_REFUSED"
                row.update(accepted=proposal["passed"], status=proposal["status"])
                output.mkdir(parents=True, exist_ok=True)
                with (output / "RENEWAL_WITNESSES.jsonl").open("a") as journal:
                    journal.write(json.dumps(row, allow_nan=False) + "\n")
                return proposal

            sys.modules["rpccr_planner"] = SimpleNamespace(construct=construct)

        def solve(self, vehicle, goal):
            adapter = self.adapter
            terminal = adapter.actions is not None and adapter.action_index == len(adapter.actions) - 1
            if terminal and adapter.action_remaining == 0:
                if adapter.replan_count >= adapter.max_replans:
                    raise RuntimeError("RENEWAL_REGISTERED_PLAN_BUDGET")
                if np.linalg.norm(vehicle.d.qvel[:2]) > .03:
                    raise RuntimeError("RENEWAL_REQUIRES_MEASURED_STATIONARY_STATE")
            return super().solve(vehicle, goal)

    drive.build_solver = lambda _, task, vehicle, output, source: Renewal(task, vehicle, output)


def audit(task):
    scope = OUT / KEY / METHOD / "drive"
    profile = scope / "profile"
    baseline = PARENT / KEY / "RP-CCR/drive"
    result = paired.read(scope / "RESULT.json")
    n = paired.read(baseline / "RESULT.json")["normal_native"]
    setup = paired.read(scope / "vehicle/SETUP.json")
    inputs = {row["native_tick"]: row for row in paired.read(profile / "RPCCR_LIVE_INPUTS.json")}
    rows = [json.loads(line) for line in (profile / "RENEWAL_WITNESSES.jsonl").read_text().splitlines()]
    accepted = [row for row in rows if row["accepted"]]
    with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as actual, np.load(
        baseline / "vehicle/NATIVE_TRACE.npz", allow_pickle=False,
    ) as prior:
        exact_prefix_max_error = None
        if result["normal_native"] >= n:
            exact_prefix_max_error = max(float(np.max(np.abs(actual[key][:n] - prior[key][:n]), initial=0))
                                         for key in ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat"))
        cross = np.flatnonzero(actual["qpos"][:, 0] >= 0)
        for row in rows:
            tick = row["origin_native"]
            source = inputs[tick]
            assert source["body"] == row["origin_body"]
            if tick:
                assert np.array_equal(source["body"][:2], actual["qpos"][tick - 1, :2])
                assert np.array_equal(source["steering"]["position"], actual["qpos"][tick - 1, [7, 9]])
                assert np.linalg.norm(actual["qvel"][tick - 1, :2]) <= .03
            if row["accepted"]:
                origin = dict(source, sim_time=tick*.01, body_measured_at=tick*.01,
                              sent_at=tick*.01, dynamic_discovered=False)
                public = rpccr_pose.public_setup(setup)
                states, _, _, _ = rpccr_pose.predict(public, origin, row["profile"], tail=False)
                legal, lower = predict_stop(setup, origin, {"actions": row["profile"], "state_path": states})
                assert legal and lower == row["stop_2200_lower_m"] and lower >= rpccr_pose.REQUIRED
    assert len(rows) <= 5 and all(row["retained_stop"] for row in accepted)
    assert len(accepted) + 1 >= len(rows) and all(row["accepted"] for row in rows[:-1])
    out = {
        "passed": True, "independent_process": True, "checked_full_stop_certificates": len(accepted),
        "attempted_plans": len(rows), "accepted_plans": len(accepted),
        "first_cross_x0_native": int(cross[0] + 1) if len(cross) else None,
        "baseline_normal_prefix_steps": n, "prefix_max_numeric_error": exact_prefix_max_error,
        "planning_origins": [row["origin_native"] for row in rows],
    }
    with (scope / "RENEWAL_INDEPENDENT_AUDIT.json").open("x") as stream:
        json.dump(out, stream, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("preflight", "drive", "audit"))
    args = parser.parse_args()
    assert os.sched_getaffinity(0) == {2}
    task = paired.read(OUT / "TASKS.json")["tasks"][KEY]
    assert not task["dynamic"] and task["start_goal_distance_m"] == 8.0
    assert task["normal_native_cap"] == 24000 and task["stop_native"] == 2200
    proof = paired.read(PARENT / KEY / "PAIR_READBACK.json")
    for name, expected in proof["local_inputs"].items():
        assert drive.pilot.sha(ROOT / name) == expected, name
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.stage == "preflight":
            global_run.static.preflight(task, "RP-CCR")
            assert callable(rpccr_pose.library().stop_lower)
            return
        source = paired.read(OUT / "SOURCE_READBACK.json")
        for name, expected in source["files"].items():
            assert drive.pilot.sha(ROOT / name) == expected, name
        if args.stage == "audit":
            audit(task)
            return
        assert not (OUT / KEY / METHOD).exists()
        drive.OUT = paired.OUT = OUT
        paired.REFERENCE = PARENT
        install_solver(task)
        paired.run(task, METHOD, source)


if __name__ == "__main__":
    main()
