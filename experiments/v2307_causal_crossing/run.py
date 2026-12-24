"""Apply the measurement-only certified macro and retain each terminal brake."""
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

from policy import Gate, KERNEL, ROOT, SCORER, SPEED, load

HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2307_causal_crossing"
SCOPE = OUT / "visible_crossing_B/REFERENCE/drive"
TASKS = SCORER.CROSSINGS / "TASKS.json"
PRIOR = load("v2305_scene_binding", ROOT / "experiments/v2305_crossing_brake/branch.py")


def current_origin(vehicle):
    body = list(vehicle.body())
    yaw = body[2]
    v = vehicle.d.qvel
    data = KERNEL.initial({
        "body": body, "steering": {"position": vehicle.d.qpos[[7, 9]], "velocity": v[[6, 8]]},
        "controller_memory": {"last_ctrl": vehicle.adapter.last.tolist(), "integral": vehicle.adapter.integral},
    })
    data["state"][4] = float(-v[0]*math.sin(yaw) + v[1]*math.cos(yaw))
    return data


def execute(vehicle, gate, output, task):
    prediction = output / "predictions"
    prediction.mkdir()
    coverage_end = None
    last_track_error = None
    termination = "NORMAL_HORIZON"

    def scan():
        nonlocal last_track_error
        packet = vehicle.scan()
        if last_track_error is None:
            try:
                gate.observe(packet)
            except (AssertionError, RuntimeError) as exc:
                last_track_error = f"{type(exc).__name__}: {exc}"
        return packet

    def forecast(index, origin, forward):
        if last_track_error is not None:
            return {"admitted": False, "reason": "TRACKER_REJECTED", "error": last_track_error}
        try:
            receipt, trajectory = gate.certify(origin, forward)
        except (AssertionError, ValueError, RuntimeError) as exc:
            return {"admitted": False, "reason": "PREDICTION_REJECTED",
                    "error": f"{type(exc).__name__}: {exc}"}
        if trajectory is not None:
            file = prediction / f"{index:05d}_{'forward' if forward else 'hold'}.npz"
            np.savez_compressed(file, states=trajectory[0], ctrl=trajectory[1])
            receipt["prediction_path"] = str(file.relative_to(output))
            receipt["prediction_sha256"] = PRIOR.drive.pilot.sha(file)
        return receipt

    with (output / "CAUSAL_DECISIONS.jsonl").open("x", buffering=1) as journal:
        while vehicle.count < task["normal_native_cap"]:
            index = vehicle.count
            body = vehicle.body()
            if math.dist(body[:2], task["goal_xy"]) <= .20 and abs(math.remainder(
                body[2]-task["goal_yaw"], 2*math.pi
            )) <= .15:
                termination = "POSE_STOP_TRIGGER"
                break
            packet = scan()
            origin = current_origin(vehicle)
            row = {"native_tick": index, "time": packet["time"], "origin": origin}
            if coverage_end is None:
                row["hold"] = forecast(index, origin, False)
                if not row["hold"]["admitted"]:
                    row["selected"] = "REFUSE"
                    journal.write(json.dumps(row, allow_nan=False) + "\n")
                    raise RuntimeError("INITIAL_CAUSAL_HOLD_NOT_ADMITTED")
            row["forward"] = forecast(index, origin, True)
            if row["forward"]["admitted"]:
                selected = "FORWARD"
            else:
                if "hold" not in row:
                    row["hold"] = forecast(index, origin, False)
                selected = "HOLD" if row["hold"]["admitted"] else "TERMINAL_STOP"
            row["selected"] = selected
            if selected != "TERMINAL_STOP":
                coverage_end = index + 2300
            row["certified_until_native"] = coverage_end
            journal.write(json.dumps(row, allow_nan=False) + "\n")
            if selected == "TERMINAL_STOP":
                termination = "NO_FRESH_CERTIFICATE"
                break
            assert coverage_end >= index + 2300
            for offset in range(100):
                if offset and offset % 5 == 0:
                    scan()
                vehicle.step(SPEED if selected == "FORWARD" else 0., 0., False)
            if vehicle.count % 500 == 0:
                PRIOR.drive.pilot.write(output / "PROGRESS.json", {
                    "native": vehicle.count, "goal_distance_m": math.dist(vehicle.body()[:2], task["goal_xy"]),
                })

    prefix = vehicle.count
    assert coverage_end is not None and coverage_end >= prefix + 2200
    if len(vehicle.sensor_rows) and vehicle.sensor_rows[-1]["native_tick"] == prefix:
        tail_scans_begin_at = 5
    else:
        tail_scans_begin_at = 0
    for offset in range(2200):
        if offset >= tail_scans_begin_at and offset % 5 == 0:
            vehicle.scan()
        vehicle.step(0., 0., False)
    return prefix, termination


def main():
    assert os.sched_getaffinity(0) == {2}
    proof = PRIOR.read(OUT / "SOURCE_READBACK.json")
    assert PRIOR.read(OUT / "PREFLIGHT.json")["passed"]
    old = PRIOR.read(ROOT / "runs/v2305_crossing_brake/SOURCE_READBACK.json")
    task = PRIOR.read(TASKS)["tasks"]["visible_crossing_B"]
    assert task["dynamic"] and task["stop_native"] == 2200 and task["normal_native_cap"] == 8500
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for path, sha in (old["files"] | proof["files"]).items():
            assert PRIOR.drive.pilot.sha(ROOT / path) == sha, path
        SCOPE.mkdir(parents=True, exist_ok=False)
        vehicle = None
        stage = "INITIALIZATION"
        write = PRIOR.drive.pilot.write
        try:
            scene = PRIOR.bind_scene(task)
            vehicle = PRIOR.drive.pilot.create_vehicle(SCOPE, task)
            assert type(vehicle.actor) is scene.Actor and vehicle.count == 0
            setup = PRIOR.read(vehicle.out / "SETUP.json")
            baseline = SCORER.CROSSINGS / task["task_id"] / "REFERENCE/drive/vehicle"
            assert setup["model_sha256"] == PRIOR.read(baseline / "SETUP.json")["model_sha256"]
            with np.load(baseline / "INITIAL_STATE.npz", allow_pickle=False) as initial:
                assert np.array_equal(initial["state"], vehicle.initial)
            gate = Gate(setup)
            stage = "CAUSAL_REFERENCE"
            normal, end = execute(vehicle, gate, SCOPE, task)
            result = vehicle.finish()
            stage = "REPLAY_AND_AUDIT"
            from qualify_capability import replay_capability

            write(SCOPE / "REPLAY.json", replay_capability(vehicle))
            write(SCOPE / "SOURCE_MANIFEST.json", {
                "remote_source_barrier": True, "task": task["task_id"], "commit": proof["commit"],
                "readback_sha256": PRIOR.drive.pilot.sha(OUT / "SOURCE_READBACK.json"),
            })
            write(SCOPE / "CAPABILITY_SUMMARY.json", {
                "method": "CAUSAL_REFERENCE", "actual_native": vehicle.count,
                "recorded_native": len(vehicle.rows), "normal_native": normal, "stop_native": 2200,
                "bad_contacts": result["bad_contacts"], "minimum_clearance_m": result["minimum_actual_clearance_m"],
                "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": 0,
            })
            distance = math.dist(vehicle.body()[:2], task["goal_xy"])
            heading = abs(math.remainder(vehicle.body()[2]-task["goal_yaw"], 2*math.pi))
            result.update(method="CAUSAL_REFERENCE", formal_task=False, task=task["task_id"],
                          normal_native=normal, stop_native=2200, full_stop_complete=True, termination=end,
                          goal_distance_m=distance, heading_error_rad=heading,
                          development_pose_arrival=distance <= .45 and heading <= .15
                          and result["final_translation_speed_m_s"] <= .03, historical_controls_used=False)
            script = ROOT / "experiments/v2281_strong_common_comparison/independent_audit.py"
            subprocess.run([sys.executable, "-B", str(script), str(SCOPE), "CAUSAL_REFERENCE"], check=True)
            subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(SCOPE)], check=True)
            write(SCOPE / "RESULT.json", result)
        except Exception as exc:
            if vehicle is not None and vehicle.rows:
                vehicle.finish()
            write(SCOPE / "FAILURE.json", {"stage": stage, "error": str(exc), "error_type": type(exc).__name__,
                    "actual_native": vehicle.count if vehicle is not None else 0,
                    "recorded_native": len(vehicle.rows) if vehicle is not None else 0, "formal_task": False})
            raise


if __name__ == "__main__":
    main()
