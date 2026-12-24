"""Run one frozen static development task with a qualified Phase vehicle."""
import argparse
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from types import FunctionType

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2291_comparison_development"
HERE = ROOT / "experiments/v2291_comparison_development"
OLD = ROOT / "experiments/v2281_strong_common_comparison"
sys.path.insert(0, str(ROOT / "experiments/v2282_paired_long_horizon"))
import route_pilot as pilot

METHODS = ("REFERENCE", "RPP", "MPPI", "DWA", "RP-CCR")
CADENCE = 5
RECOVERY_CAP = 200
COLLISION = {
    "RPP_REFUSED:RegulatedPurePursuitController detected collision ahead!",
    "RPP_REFUSED:EXECUTABLE_RPP_PROJECTED_PAIR_COLLISION",
    "MPPI_REFUSED:EXECUTABLE_FILTERED_TRAJECTORY_COLLISION",
}


def create_vehicle(output, task):
    legacy = Path("/opt/phase-user/catkin_ws/src/mk-mini")
    assert Path.cwd() == legacy and os.environ["PHASE_REPO"] == str(ROOT)
    sys.path[:0] = [str(legacy / "experiments/phase_rpccr_p0b64_v1"),
                    str(ROOT / "experiments/v858_nav2_verified"), str(OLD)]
    os.environ.update({
        "PHASE_FIELD_CASE": task["case_id"],
        "PHASE_TASK_START_XY": json.dumps(task["start_xy"]),
        "PHASE_TASK_START_YAW": str(task["start_yaw"]),
    })
    from action_snapshot_worker import B

    guard = B.write_guard
    B.write_guard = FunctionType(guard.__code__, dict(guard.__globals__, OUT=output))
    from vehicle import Vehicle

    vehicle = Vehicle(output / "vehicle", task["case_id"], task["seed"], dynamic=False)
    body = vehicle.body()
    assert vehicle.count == vehicle.d.time == 0 and vehicle.actor is None
    assert math.dist(body[:2], task["start_xy"]) <= 1e-8
    assert abs(math.remainder(body[2] - task["start_yaw"], math.tau)) <= 1e-8
    assert vehicle.known == json.loads(pilot.KNOWN.read_text())
    return vehicle


class Reference:
    def __init__(self, task):
        self.path = np.asarray(task["path"])
        self.cursor = 0

    def solve(self, vehicle, goal):
        packet = vehicle.scan()
        x, y, yaw, _, _ = vehicle.body()
        forward = np.asarray([math.cos(yaw), math.sin(yaw)])
        rear = np.asarray([x, y]) - 0.3 * forward
        self.cursor += int(np.argmin(np.linalg.norm(self.path[self.cursor:, :2] - rear, axis=1)))
        remaining = self.path[self.cursor:, :2] - rear
        farther = np.flatnonzero(np.linalg.norm(remaining, axis=1) >= 0.45)
        target = remaining[farther[0] if len(farther) else -1]
        curvature = 2 * np.dot(target, [-forward[1], forward[0]]) / np.dot(target, target)
        return 0.08, 0.08 * float(np.clip(curvature, -1/1.32, 1/1.32)), packet


class DWA:
    def __init__(self, source):
        self.reference = pilot.load("v2291_dwa", ROOT / "experiments/v1676_dwa_bounded_proposal/reference.py")
        self.config = json.loads((ROOT / "runs/v1806_dwa_common_phase/REFERENCE_CONFIG.json").read_text())
        self.source = source

    def solve(self, vehicle, goal):
        packet = vehicle.scan()
        ranges = np.asarray(packet["ranges"])
        angles = packet["yaw"] + np.arange(len(ranges)) * math.tau / len(ranges)
        points = np.asarray(packet["xy"]) + ranges[:, None] * np.column_stack((np.cos(angles), np.sin(angles)))
        query, counts, _, _, _ = self.reference.bind(np, self.source, self.config)
        command, _ = query(list(vehicle.body()), goal, points[ranges < 3.0 - 1e-8])
        return *map(float, command), {"scan": packet, "work": counts}


class RPCCR:
    def __init__(self, task, vehicle, output):
        from rpccr_bridge import LiveRPCCR

        os.environ.update(V2281_RPCCR_SEARCH_WALL_S="60",
                          V2281_RPCCR_SEARCH_MAX_EXPANSIONS="300000",
                          V2281_RPCCR_ALLOW_REPLAN="0", V2281_RPCCR_MAX_REPLANS="0")
        self.adapter = LiveRPCCR(ROOT, task, vehicle, output / "profile")

    def solve(self, vehicle, goal):
        scan = vehicle.scan()
        reply = self.adapter.solve({"native_tick": vehicle.count, "sim_time": float(vehicle.d.time),
                                    "body": list(vehicle.body()), "scan": scan})
        # The planner describes lengths in native ticks. Consume the
        # remaining four ticks only if this request stays within one action.
        remaining = self.adapter.action_remaining
        if remaining < CADENCE - 1:
            raise RuntimeError("RPCCR_PROFILE_CADENCE_OR_END")
        self.adapter.action_remaining -= CADENCE - 1
        return *map(float, reply["command"]), reply

    def close(self):
        self.adapter.close()


def build_solver(method, task, vehicle, output, source):
    if method == "REFERENCE":
        return Reference(task)
    if method == "RP-CCR":
        return RPCCR(task, vehicle, output)
    if method == "DWA":
        return DWA(source)
    if method == "RPP":
        pilot.BRIDGE = ROOT / "runs/v2286_rpp_plan_retention/libphase_rpp_sync_retained_plan.so"
        return pilot.Solver(task["path"])
    path = ROOT / "experiments/v2290_mppi_common_route/run.py"
    return pilot.load("v2291_mppi_adapter", path).OnlineMPPI(task["path"])


def close_solver(solver):
    if hasattr(solver, "close"):
        solver.close()


def check_reference(task, vehicle):
    root = OUT / task["task_id"] / "REFERENCE" / "drive"
    passed = json.loads((root / "RESULT.json").read_text())
    assert passed["development_pose_arrival"] and passed["final_stop_complete"]
    assert json.loads((root / "INDEPENDENT_AUDIT.json").read_text())["passed"]
    assert json.loads((root / "TRACE_AUDIT.json").read_text())["passed"]
    ref_setup = json.loads((root / "vehicle/SETUP.json").read_text())
    current = json.loads((vehicle.out / "SETUP.json").read_text())
    assert ref_setup["model_sha256"] == current["model_sha256"]
    with np.load(root / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as saved:
        assert np.array_equal(saved["state"], vehicle.initial)


def run(task, method, source):
    output = OUT / task["task_id"] / method / "drive"
    output.mkdir(parents=True)
    vehicle = create_vehicle(output, task)
    if method != "REFERENCE":
        check_reference(task, vehicle)
    goal = task["goal_xy"]
    normal = 0
    phase_end = "NORMAL_HORIZON"
    episode = None
    solver = None
    refusal_error = None
    try:
        with (output / "DECISIONS.jsonl").open("x", buffering=1) as journal:
            while vehicle.count < task["normal_native_cap"]:
                tick = vehicle.count
                body = list(vehicle.body())
                heading = abs(math.remainder(body[2] - task["goal_yaw"], math.tau))
                if math.dist(body[:2], goal) <= task["pose_stop_radius_m"] and heading <= 0.15:
                    phase_end = "POSE_STOP_TRIGGER"
                    break
                if episode is not None and tick - episode >= RECOVERY_CAP:
                    phase_end = "PREDICTED_COLLISION_RECOVERY_LIMIT"
                    break
                speed = float(np.linalg.norm(vehicle.d.qvel[:2]))
                row = {"native_tick": tick, "body": body, "planar_speed_m_s": speed,
                       "kind": "BRAKE", "command": [0.0, 0.0]}
                if episode is None or speed <= 0.005:
                    if solver is None:
                        solver = build_solver(method, task, vehicle, output, source)
                    try:
                        v, w, receipt = solver.solve(vehicle, goal)
                    except RuntimeError as exc:
                        if str(exc) not in COLLISION:
                            row.update(kind="TERMINAL_REFUSAL", error=str(exc))
                            journal.write(json.dumps(row) + "\n")
                            phase_end = str(exc)
                            refusal_error = str(exc)
                            break
                        if episode is None:
                            episode = tick
                        row.update(kind="PREDICTED_COLLISION_BRAKE", error=str(exc))
                        close_solver(solver)
                        solver = None
                    else:
                        if not (math.isfinite(v) and math.isfinite(w)
                                and 0.0 <= v <= 0.1 and abs(w) <= v / 1.32 + 1e-12):
                            phase_end = "COMMON_COMMAND_DOMAIN_REFUSAL"
                            row.update(kind="TERMINAL_REFUSAL", native_command=[v,w])
                            journal.write(json.dumps(row, allow_nan=False) + "\n")
                            break
                        row.update(kind="APPLY", command=[v, w], receipt=receipt,
                                   resumed=episode is not None)
                        episode = None
                journal.write(json.dumps(row, allow_nan=False) + "\n")
                for _ in range(CADENCE):
                    vehicle.step(*row["command"], stale=row["kind"] != "APPLY")
                if vehicle.count % 500 == 0:
                    pilot.write(output / "PROGRESS.json", {
                        "native": vehicle.count, "goal_distance_m": math.dist(vehicle.body()[:2], goal)
                    })
        normal = vehicle.count
        for _ in range(task["stop_native"]):
            vehicle.step(0.0, 0.0, False)
        summary = vehicle.finish()
        from qualify_capability import replay_capability

        pilot.write(output / "REPLAY.json", replay_capability(vehicle))
        pilot.write(output / "SOURCE_MANIFEST.json", {
            "remote_source_barrier": True, "task": task["task_id"],
            "task_sha256": pilot.sha(OUT / "TASKS.json"),
            "readback_sha256": pilot.sha(OUT / "SOURCE_READBACK.json"),
        })
        pilot.write(output / "CAPABILITY_SUMMARY.json", {
            "method": method, "actual_native": vehicle.count, "recorded_native": len(vehicle.rows),
            "normal_native": normal, "stop_native": task["stop_native"], "bad_contacts": summary["bad_contacts"],
            "minimum_clearance_m": summary["minimum_actual_clearance_m"],
            "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": len(vehicle.sensor_rows),
        })
        result = dict(summary)
        result.update(formal_task=False, method=method, task=task["task_id"], normal_native=normal,
                      stop_native=task["stop_native"], final_stop_complete=True, termination=phase_end,
                      template_goal_reported_by_vehicle=summary["goal_distance_m"],
                      goal_distance_m=math.dist(vehicle.body()[:2], goal),
                      heading_error_rad=abs(math.remainder(vehicle.body()[2] - task["goal_yaw"], math.tau)),
                      technical_refusal=refusal_error)
        # Use the new task endpoint, never the arena template's long-route goal.
        result["development_pose_arrival"] = (
            result["goal_distance_m"] <= 0.45 and result["heading_error_rad"] <= 0.15
            and result["final_translation_speed_m_s"] <= 0.03
        )
        subprocess.run([sys.executable, "-B", str(OLD / "independent_audit.py"), str(output), method],
                       check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "trace_audit.py"), str(output)], check=True)
        pilot.write(output / "RESULT.json", result)
    except Exception as exc:
        if vehicle.rows:
            vehicle.finish()
        pilot.write(output / "FAILURE.json", {"error": str(exc), "actual_native": vehicle.count,
                    "recorded_native": len(vehicle.rows), "formal_task": False})
        raise
    finally:
        if solver is not None:
            close_solver(solver)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("open_straight", "open_turn"))
    parser.add_argument("method", choices=METHODS)
    args = parser.parse_args()
    assert os.sched_getaffinity(0) == {2}
    frozen = json.loads((OUT / "SOURCE_READBACK.json").read_text())
    assert frozen["files"][str((OUT / "TASKS.json").relative_to(ROOT))] == pilot.sha(OUT / "TASKS.json")
    for name, digest in frozen["files"].items():
        assert pilot.sha(ROOT / name) == digest, name
    task = json.loads((OUT / "TASKS.json").read_text())["tasks"][args.task]
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(task, args.method, frozen["files"])


if __name__ == "__main__":
    main()
