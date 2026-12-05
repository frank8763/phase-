"""Bounded refusal recovery using the frozen V2282 vehicle and RPP inputs."""
import argparse
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2285_rpp_brake_reobserve"
sys.path.insert(0, str(ROOT / "experiments/v2282_paired_long_horizon"))
import route_pilot as pilot

ROUTE = pilot.OUT / "PUBLIC_ROUTE.json"
BRIDGE = ROOT / "runs/v2283_rpp_parameter_binding/libphase_rpp_sync_registered.so"
COLLISION = {
    "RPP_REFUSED:RegulatedPurePursuitController detected collision ahead!",
    "RPP_REFUSED:EXECUTABLE_RPP_PROJECTED_PAIR_COLLISION",
}
CADENCE = 5
RECOVERY_LIMIT = 200
MOTION_LIMIT = 0.005
METHOD = "RPP"
SOLVER = None


def gate():
    remote = json.loads((OUT / "SOURCE_READBACK.json").read_text())
    required = (Path(__file__), BRIDGE, ROUTE)
    for path in required:
        assert str(path.relative_to(ROOT)) in remote["files"]
    for name, digest in remote["files"].items():
        assert pilot.sha(ROOT / name) == digest, name
    return {"commit": remote["commit"], "route_sha256": pilot.sha(ROUTE),
            "bridge_sha256": pilot.sha(BRIDGE), "runner_sha256": pilot.sha(Path(__file__))}


def run(entry_only):
    identity = gate()
    if not entry_only:
        entry = json.loads((OUT / "entry/RESULT.json").read_text())
        assert entry["native_steps"] == 0 and entry["identity"] == identity
    route = json.loads(ROUTE.read_text())
    task = pilot.task_definition()
    assert route["task_id"] == task["task_id"] and route["frame"] == "rear_axle"
    assert route["continuous_static_clearance_lower_m"] >= 0.22
    path = OUT / ("entry" if entry_only else "drive")
    path.mkdir()
    vehicle = pilot.create_vehicle(path, task)
    pilot.BRIDGE = BRIDGE
    goal = task["goal_xy"]
    build_solver = pilot.Solver if SOLVER is None else SOLVER
    solver = build_solver(route["path"])
    previous = None
    brake_steps = replies = refusals = resume_count = 0
    terminal = "NORMAL_HORIZON"
    try:
        if entry_only:
            _, _, receipt = solver.solve(vehicle, goal)
            pilot.write(path / "RESULT.json", {"native_steps": vehicle.count,
                        "first_reply": receipt, "identity": identity})
            return
        with (path / "DECISIONS.jsonl").open("x", buffering=1) as journal:
            while vehicle.count < pilot.RUN_LIMIT:
                if math.dist(vehicle.body()[:2], goal) <= 0.37:
                    terminal = "APPROACH_STOP_TRIGGER"
                    break
                tick = vehicle.count
                speed = float(np.linalg.norm(vehicle.d.qvel[:2]))
                if previous is not None and tick - previous >= RECOVERY_LIMIT:
                    terminal = "BOUNDED_BRAKE_REOBSERVE_EXHAUSTED"
                    break
                decision = {"native_tick": tick, "planar_speed_m_s": speed, "command": [0.0, 0.0]}
                if previous is not None and speed > MOTION_LIMIT:
                    decision["kind"] = "WAIT_FOR_BRAKE"
                else:
                    if solver is None:
                        solver = build_solver(route["path"])
                    try:
                        v, w, receipt = solver.solve(vehicle, goal)
                    except RuntimeError as exc:
                        if str(exc) not in COLLISION:
                            raise
                        if previous is None:
                            previous = tick
                        decision.update(kind="PREDICTED_COLLISION_BRAKE", error=str(exc),
                                        scan=vehicle.sensor_rows[-1])
                        refusals += 1
                        solver.close()
                        solver = None
                    else:
                        decision.update(kind="SOLVER_REPLY", command=[v, w], receipt=receipt,
                                        resumes_after_braking=previous is not None)
                        resume_count += int(previous is not None)
                        replies += 1
                        previous = None
                braking = decision["kind"] != "SOLVER_REPLY"
                journal.write(json.dumps(decision, allow_nan=False) + "\n")
                for _ in range(CADENCE):
                    vehicle.step(*decision["command"], stale=braking)
                brake_steps += CADENCE * int(braking)
                if vehicle.count % 500 == 0:
                    pilot.write(path / "PROGRESS.json", {
                        "normal_native": vehicle.count, "brake_native": brake_steps,
                        "goal_distance_m": math.dist(vehicle.body()[:2], goal),
                        "refusals": refusals, "resumed": resume_count,
                    })
        normal = vehicle.count
        for _ in range(pilot.STOP):
            vehicle.step(0.0, 0.0, False)
        summary = vehicle.finish()
        from qualify_capability import replay_capability
        pilot.write(path / "REPLAY.json", replay_capability(vehicle))
        pilot.write(path / "SOURCE_MANIFEST.json", {"identity": identity, "remote_source_barrier": True})
        pilot.write(path / "CAPABILITY_SUMMARY.json", {
            "method": METHOD, "actual_native": vehicle.count, "recorded_native": len(vehicle.rows),
            "normal_native": normal, "stop_native": pilot.STOP, "bad_contacts": summary["bad_contacts"],
            "minimum_clearance_m": summary["minimum_actual_clearance_m"],
            "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": replies + refusals,
        })
        subprocess.run([sys.executable, "-B", str(pilot.OLD / "independent_audit.py"), str(path), METHOD],
                       cwd=ROOT, check=True)
        subprocess.run([sys.executable, "-B", str(Path(__file__)), "audit"], cwd=ROOT, check=True)
        pilot.write(path / "RESULT.json", {
            "method": METHOD, "formal_task": False, "normal_native": normal, "brake_native": brake_steps,
            "stop_native": pilot.STOP, "refusals": refusals, "resumed": resume_count, "terminal": terminal,
            "position_and_stop_endpoint": summary["goal_distance_m"] <= 0.45
            and summary["final_translation_speed_m_s"] <= 0.03,
            "heading_error_rad": abs(math.remainder(vehicle.body()[2] - task["goal_yaw"], math.tau)),
            **summary,
        })
    except Exception as error:
        if vehicle.rows:
            vehicle.finish()
        pilot.write(path / "FAILURE.json", {"error": str(error), "formal_task": False,
                    "actual_native": vehicle.count, "recorded_native": len(vehicle.rows)})
        raise
    finally:
        if solver is not None:
            solver.close()


def audit():
    path = OUT / "drive"
    summary = json.loads((path / "CAPABILITY_SUMMARY.json").read_text())
    commands = json.loads((path / "vehicle/BODY_COMMANDS.json").read_text())
    with np.load(path / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        planar_speeds = np.linalg.norm(trace["qvel"][:, :2], axis=1)
    recovery = None
    refused = resumed = braking = 0
    with (path / "DECISIONS.jsonl").open() as journal:
        rows = [json.loads(line) for line in journal]
    assert len(commands) == summary["normal_native"] + pilot.STOP
    assert len(rows) * CADENCE == summary["normal_native"]
    for index, row in enumerate(rows):
        tick = index * CADENCE
        assert row["native_tick"] == tick
        kind, speed = row["kind"], row["planar_speed_m_s"]
        if tick:
            assert abs(speed - planar_speeds[tick - 1]) <= 1e-12
        assert recovery is None or tick - recovery < RECOVERY_LIMIT
        if kind == "PREDICTED_COLLISION_BRAKE":
            assert row["error"] in COLLISION and row["scan"]["native_tick"] == tick
            assert recovery is None or speed <= MOTION_LIMIT
            if recovery is None:
                recovery = tick
            refused += 1
        elif kind == "WAIT_FOR_BRAKE":
            assert recovery is not None and speed > MOTION_LIMIT
        else:
            assert kind == "SOLVER_REPLY" and row["receipt"]["native_tick"] == tick
            assert row["resumes_after_braking"] == (recovery is not None)
            if recovery is not None:
                assert speed <= MOTION_LIMIT
                resumed += 1
                recovery = None
        brake = kind != "SOLVER_REPLY"
        braking += int(brake) * CADENCE
        if brake:
            assert row["command"] == [0.0, 0.0]
        assert all(c[1:3] == row["command"] and c[-1] is brake
                   for c in commands[tick:tick+CADENCE])
    assert all(c[1:3] == [0.0, 0.0] for c in commands[summary["normal_native"]:])
    pilot.write(path / "BRAKE_AUDIT.json", {
        "passed": True, "brake_native": braking, "refusals": refused, "resumed": resumed,
        "all_stop_requests_zero": True,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("entry", "drive", "audit"))
    args = parser.parse_args()
    assert os.sched_getaffinity(0) == {2}
    if args.stage == "audit":
        audit()
        return
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args.stage == "entry")


if __name__ == "__main__":
    main()
