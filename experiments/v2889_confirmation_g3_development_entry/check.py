"""First actual closed-loop G3 development assignment."""

from contextlib import ExitStack
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
ASSIGNMENT = "D101_static__RP-CCR"
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe")]
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2860_confirmation_g2_first_probe import plant as static_plant
from experiments.v2870_confirmation_g2_dynamic_inputs import plant as dynamic_plant
from experiments.v2884_confirmation_g3_episode_contract.drive import execute, stopped_goal
from experiments.v2888_confirmation_g3_live_backend.backend import LiveBackend

read, save = entry.inputs.read, entry.save


class MeasuredBackend(LiveBackend):
    def measure(self):
        origin = super().measure()
        return {**origin, "velocity": self.vehicle.d.qvel[:2].tolist()}


def task_inputs():
    design = entry.inputs.DESIGN
    rows = read(design / "ASSIGNMENTS.json")["assignments"]
    registered, = [row for row in rows if row["assignment_id"] == ASSIGNMENT]
    task, = [row for row in read(design / "TASKS.json")["tasks"] if row["task_id"] == registered["task_id"]]
    layout, = [row for row in read(design / "REGISTRATION.json")["layouts"] if row["layout_id"] == task["layout_id"]]
    assert registered["split"] == task["split"] == layout["split"] == "development"
    sys.path.insert(0, str(design))
    from geometry import path_bytes, reference

    rear, _, _, _ = reference(layout)
    screened = read(RUNS / "v2852_confirmation_redesign/GEOMETRY.json")
    witness, = [row for row in screened["layouts"] if row["layout_id"] == task["layout_id"]]
    assert witness["geometry_passed"] and entry.inputs.digest(path_bytes(rear)) == witness["reference"]["path_sha256"]
    return layout, {**task, "case_id": "WEST_EAST", "seed": task["sensor_seed"],
                    **{key: layout[key] for key in ("start_xy", "goal_xy", "start_yaw", "goal_yaw")},
                    "path": rear[:, :3].tolist(), "method": registered["method"]}


def capture(drive, source):
    runner, driver, fixed, _ = entry.contracts()
    layout, task = task_inputs()
    binding = entry.inputs.evaluator_inputs(layout, task, "")
    known, sensor, actor = layout["known"], binding["sensor"], binding["actor"]
    save(drive / "PUBLIC_TASK.json", {key: task[key] for key in
         ("layout_id", "task_id", "goal_xy", "goal_yaw", "path", "method")})
    save(drive / "PUBLIC_MAP.json", known)
    if actor is None:
        vehicle = static_plant.create(driver, drive, task, known, sensor)
    else:
        vehicle = dynamic_plant.create(driver, drive, task, known, sensor, actor)
    try:
        public = runner.worker.public_setup(read(vehicle.out / "SETUP.json"))
        with (drive / "DECISIONS.jsonl").open("xb") as stream:
            def emit(value):
                stream.write(entry.inputs.encode(value))
                stream.flush()

            with MeasuredBackend(vehicle, public, fixed, task, task["method"], OUT, source["files"], emit) as backend:
                outcome = execute(backend, task, task["method"], actor is not None, emit)
        stats = vehicle.finish()
        if outcome["execution"] == "unexecuted":
            assert vehicle.count == 0
            save(drive / "RESULT.json", {
                "assignment_id": ASSIGNMENT, "classification": "unexecuted",
                "independent_audit_complete": False, "vehicle_steps": 0, "reason": outcome["termination"],
            })
            return
        assert stats["actual_native"] == stats["fully_recorded_native"] == stats["root_guard_native_count"]
        assert stats["minimum_actual_clearance_m"] >= .15 and stats["bad_contacts"] == 0
        assert stats["final_translation_speed_m_s"] <= .03
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == vehicle.count
        assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        save(drive / "REPLAY.json", replay)
        save(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "commit": source["git"]["commit"]})
        records = map(json.loads, (drive / "DECISIONS.jsonl").read_text().splitlines())
        native_calls = sum(row["result"].get("solver_calls", 0)
                           for row in records if row["kind"] == "worker_result")
        save(drive / "CAPABILITY_SUMMARY.json", {"method": ASSIGNMENT, "actual_native": vehicle.count,
             "recorded_native": vehicle.count, "stop_native": 2200,
             "minimum_clearance_m": stats["minimum_actual_clearance_m"], "bad_contacts": stats["bad_contacts"],
             "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": native_calls})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), ASSIGNMENT], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive)], check=True)
        report = read(drive / "CAUSAL_AUDIT.json")
        assert report["passed"] and report["native_ticks"] == vehicle.count
        if outcome["classification"] == "strict_arrival":
            assert stopped_goal(vehicle.body(), vehicle.d.qvel[:2], task)
        save(drive / "RESULT.json", {
            **outcome, "assignment_id": ASSIGNMENT, "independent_audit_complete": True,
            "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            "goal_distance_m": stats["goal_distance_m"],
            "solver_calls": native_calls, "replay_error": 0., "bad_contacts": 0,
        })
    finally:
        if vehicle.count and not hasattr(vehicle, "finished_summary"):
            vehicle.finish()


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert int(os.environ["PHASE_HOST_NET_INODE"]) != Path("/proc/self/ns/net").stat().st_ino
    with ExitStack() as stack:
        for name in ("v1643_formal_parent_metadata/OWNER.lock", "v648_static_unknown/execution.lock"):
            lock = stack.enter_context((RUNS / name).open("rb"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        source = read(OUT / "SOURCE_READBACK.json")
        for path, expected in source["files"].items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == expected, path
        drive = OUT / "drive"
        drive.mkdir()
        try:
            capture(drive, source)
        except Exception as error:
            save(drive / "FAILURE.json", {"assignment_id": ASSIGNMENT, "classification": "technical_censor",
                 "independent_audit_complete": False, "type": type(error).__name__, "error": str(error)})
            raise


if __name__ == "__main__":
    main()
