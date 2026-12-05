"""Run one preregistered oracle hold with the original native safety driver."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2299_visible_crossing_reference"
sys.path.insert(0, str(ROOT / "experiments/v2291_comparison_development"))
import drive


class OracleReference(drive.Reference):
    def __init__(self, task, wait_ticks):
        super().__init__(task)
        self.wait_ticks = wait_ticks

    def solve(self, vehicle, goal):
        if vehicle.count < self.wait_ticks:
            return 0.0, 0.0, vehicle.scan()
        return super().solve(vehicle, goal)


def main():
    assert os.sched_getaffinity(0) == {2}
    manifest = json.loads((OUT / "SOURCE_READBACK.json").read_text())
    for name, digest in manifest["files"].items():
        assert drive.pilot.sha(ROOT / name) == digest, name
    tasks = json.loads((OUT / "TASKS.json").read_text())["tasks"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=tuple(tasks))
    task = tasks[parser.parse_args().task]
    assert task["dynamic"] and task["stop_native"] == 2200
    assert task["normal_native_cap"] == 8500
    scope = OUT / task["task_id"] / "REFERENCE"
    worker = ROOT / "experiments/v855_renewal_worker"
    sys.path.insert(0, str(worker))
    scene = drive.pilot.load("dynamic_scene", HERE / "scene.py")
    scene.ACTOR_TASK = task
    assert "dynamic_scene" not in sys.modules
    sys.modules["dynamic_scene"] = scene

    def create_vehicle(output, definition):
        try:
            vehicle = drive.pilot.create_vehicle(output, definition)
            assert type(vehicle.actor) is scene.Actor
            return vehicle
        except Exception as exc:
            drive.pilot.write(output / "FAILURE.json", {
                "stage": "INITIALIZATION", "error_type": type(exc).__name__,
                "error": str(exc), "actual_native": 0, "recorded_native": 0,
                "formal_task": False,
            })
            raise

    def build_solver(method, definition, vehicle, output, source):
        assert method == "REFERENCE"
        wait_ticks = round(definition["oracle_wait_s"] / vehicle.dt)
        assert wait_ticks % drive.CADENCE == 0
        return OracleReference(definition, wait_ticks)

    drive.OUT = OUT
    drive.create_vehicle = create_vehicle
    drive.build_solver = build_solver
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert not scope.exists()
        drive.run(task, "REFERENCE", manifest["files"])
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"),
                        str(scope / "drive"), str(OUT / "TASKS.json"), task["task_id"]], check=True)


if __name__ == "__main__":
    main()
