"""Read settled V2282 records without launching vehicle or solver work."""
import argparse
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "runs/v2282_paired_long_horizon"
REGISTRY = ROOT / "runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json"
ARRIVAL_RADIUS_M = 0.45  # The V2281 diagnostic predicate, not a held-out endpoint.
REQUEST_SPEED_CAP_M_S = 0.08


def read(path):
    return json.loads(path.read_text())


def result_for(method, task, normal_cap, stop_steps):
    task_id = task["task_id"]
    directory = RUN / method / task_id
    result_path = directory / "DIAGNOSTIC_RESULT.json"
    if not result_path.exists():
        # A directory or an exit file alone cannot distinguish a stale
        # launch failure from a current run.
        return {"status": "NO_COMPLETE_RESULT"}

    result = read(result_path)
    if result["method"] != method or result["task_id"] != task_id or result["formal_task"]:
        raise ValueError(f"Invalid diagnostic identity: {result_path}")
    normal = result["normal_native"]
    vehicle = directory / "vehicle"
    setup = read(vehicle / "SETUP.json")
    packet = read(directory / "LIVE_SENSOR_PACKETS.json")[0]
    actor = setup["actor"]
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        time = trace["time"]
        position = trace["qpos"][:, :2]
        speed = np.linalg.norm(trace["qvel"][:, :2], axis=1)
        actor_xy = trace["mocap_pos"][:, actor["mocap_id"], :2]
    expected_actor = np.asarray(actor["anchor_xy"]) + (
        actor["amplitude_m"] * np.sin(actor["omega_rad_s"] * time + task["phase"])
    )[:, None] * np.asarray(actor["axis_xy"])
    actor_error = float(np.max(np.abs(actor_xy - expected_actor)))
    start = np.asarray(task["start_xy"])
    heading_error = math.remainder(packet["body"][2] - task["start_yaw"], math.tau)
    bound = (
        packet["native_tick"] == 0
        and packet["sim_time"] == 0.0
        and float(np.linalg.norm(np.asarray(packet["body"][:2]) - start)) <= 1e-8
        and abs(heading_error) <= 1e-8
        and setup["seed"] == task["seed"]
        and setup["case"]["id"] == task["case_id"]
        and setup["case"]["goal_xy"] == task["goal_xy"]
        and actor["phase_rad"] == task["phase"]
        and actor_error <= 1e-8
    )
    full = (
        normal == normal_cap
        and result["stop_native"] == stop_steps
        and result["recorded_native"] == len(time) == normal_cap + stop_steps
        and result["complete_record"]
        and result["replay"]["passed"]
        and result["independent_audit"]["passed"]
    )
    by_tick = np.vstack((start, position))
    travel = np.linalg.norm(np.diff(by_tick, axis=0), axis=1)
    return {
        "status": "COMPLETE_DIAGNOSTIC" if full else "INCOMPLETE_DIAGNOSTIC",
        "task_bound": bound,
        "actor_position_error_max_m": actor_error,
        "model_sha256": setup["model_sha256"],
        "initial_packet": packet,
        "normal_native": normal,
        "recorded_native": len(time),
        "replay_passed": result["replay"]["passed"],
        "independent_audit_passed": result["independent_audit"]["passed"],
        "diagnostic_arrival": result["arrival"],
        "goal_distance_m": result["goal_distance_m"],
        "minimum_clearance_m": result["minimum_clearance_m"],
        "normal_travel_m": float(travel[:normal].sum()),
        "stop_travel_m": float(travel[normal:].sum()),
        "maximum_measured_speed_m_s": float(speed[:normal].max()),
        "minimum_actor_center_distance_during_normal_m": float(
            np.linalg.norm(actor_xy[:normal] - position[:normal], axis=1).min()
        ),
        "actor_radius_m": actor["radius_m"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    cohort = read(RUN / "COHORT.json")
    tasks = {row["task"]["task_id"]: row["task"] for row in read(REGISTRY)["tasks"]}
    rows = []
    for task_id in cohort["tasks"]:
        task = tasks[task_id]
        methods = {
            method: result_for(method, task, cohort["normal_native_cap"], cohort["stop_native"])
            for method in cohort["methods"]
        }
        complete_pair = all(
            row["status"] == "COMPLETE_DIAGNOSTIC" and row["task_bound"]
            for row in methods.values()
        )
        complete_pair = complete_pair and len({row["model_sha256"] for row in methods.values()}) == 1
        packets = [row.pop("initial_packet", None) for row in methods.values()]
        complete_pair = complete_pair and packets[0] == packets[1]
        distance = math.dist(task["start_xy"], task["goal_xy"])
        rows.append({
            "task_id": task_id,
            "phase_rad": task["phase"],
            "straight_line_m": distance,
            "nominal_seconds_at_request_cap_to_arrival_radius": (
                (distance - ARRIVAL_RADIUS_M) / REQUEST_SPEED_CAP_M_S
            ),
            "matched_complete_diagnostic_pair": complete_pair,
            "methods": methods,
        })
    report = {
        "cohort": cohort["cohort"],
        "formal_task": False,
        "matched_complete_diagnostic_pairs": sum(
            row["matched_complete_diagnostic_pair"] for row in rows
        ),
        "planned_pairs": len(rows),
        "nominal_speed_is_a_request_limit_not_a_physical_bound": True,
        "rows": rows,
    }
    encoded = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output is None:
        print(encoded, end="")
    else:
        args.output.write_text(encoded)


if __name__ == "__main__":
    main()
