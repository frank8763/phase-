"""Reproduce one frozen crossing prefix and apply the complete brake tail."""
import argparse
import fcntl
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2305_crossing_brake"
REFERENCE = ROOT / "runs/v2299_visible_crossing_reference"
sys.path.insert(0, str(ROOT / "experiments/v2291_comparison_development"))
import drive

FIELDS = ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat")


def read(path):
    return json.loads(path.read_text())


def read_gzip(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def bind_scene(task):
    sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
    assert "dynamic_scene" not in sys.modules
    scene = drive.pilot.load(
        "dynamic_scene", ROOT / "experiments/v2299_visible_crossing_reference/scene.py")
    scene.ACTOR_TASK = task
    sys.modules["dynamic_scene"] = scene
    return scene


def drive_branch(task, selection, ref, output, source):
    output.mkdir(parents=True, exist_ok=False)
    vehicle = None
    tick = selection["native_tick"]
    branch_stage = "INITIALIZATION"
    try:
        scene = bind_scene(task)
        vehicle = drive.pilot.create_vehicle(output, task)
        assert type(vehicle.actor) is scene.Actor
        setup = read(vehicle.out / "SETUP.json")
        assert setup["model_sha256"] == read(ref / "vehicle/SETUP.json")["model_sha256"]
        with np.load(ref / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as data:
            assert np.array_equal(vehicle.initial, data["state"])
        commands = read(ref / "vehicle/BODY_COMMANDS.json")
        scans = read_gzip(ref / "vehicle/SENSORS.json.gz")
        contacts = read_gzip(ref / "vehicle/CONTACTS.json.gz")
        branch_stage = "EXACT_PREFIX"
        assert tick % 5 == 0
        assert [list(row) for row in vehicle.contacts[0]] == contacts[0]
        with np.load(ref / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as saved:
            trace = {name: saved[name][:tick] for name in FIELDS + ("time",)}
        for native, command in enumerate(commands[:tick]):
            if native % 5 == 0:
                assert vehicle.scan() == scans[native//5], native
            vehicle.step(command[1], command[2], command[5])
            row = vehicle.rows[-1]
            assert row["time"] == trace["time"][native], native
            for name in FIELDS:
                assert np.array_equal(row[name], trace[name][native]), (native, name)
            assert [list(item) for item in vehicle.contacts[-1]] == contacts[native+1], native
        root = list(vehicle.body())
        assert vehicle.count == tick and root[3] >= .03
        assert vehicle.scan() == scans[tick//5]
        drive.pilot.write(output / "BRANCH_ROOT.json", {
            "prefix_native": tick, "body": root, "exact_prefix": True,
            "historical_prefix_has_oracle_wait": True,
            "selection": selection, "applied_body_tail": [0.0, 0.0, False],
            "last_native_ctrl": vehicle.d.ctrl.tolist(),
        })
        branch_stage = "COMPLETE_BRAKE"
        for step in range(2200):
            if step and step % 5 == 0:
                vehicle.scan()
            vehicle.step(0.0, 0.0, False)
        result = vehicle.finish()
        assert vehicle.count == tick + 2200
        branch_stage = "REPLAY_AND_AUDIT"
        from qualify_capability import replay_capability

        drive.pilot.write(output / "REPLAY.json", replay_capability(vehicle))
        drive.pilot.write(output / "SOURCE_MANIFEST.json", {
            "remote_source_barrier": True, "task": task["task_id"],
            "commit": source["commit"], "readback_sha256": drive.pilot.sha(OUT / "SOURCE_READBACK.json"),
        })
        drive.pilot.write(output / "CAPABILITY_SUMMARY.json", {
            "method": "BRAKE", "actual_native": vehicle.count, "recorded_native": len(vehicle.rows),
            "normal_native": tick, "stop_native": 2200, "bad_contacts": result["bad_contacts"],
            "minimum_clearance_m": result["minimum_actual_clearance_m"],
            "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": 0,
        })
        release = OUT / f"{task['task_id']}_BRAKE_PREDICTION.npz"
        audit = ROOT / "experiments/v2281_strong_common_comparison/independent_audit.py"
        subprocess.run([sys.executable, "-B", str(audit), str(output), "BRAKE"], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"),
                        str(output), str(ref), str(release)], check=True)
        result.update(task=task["task_id"], method="BRAKE", formal_task=False, prefix_native=tick,
                      stop_native=2200, full_stop_complete=True, prefix_scope="ORACLE_HISTORY_REPRODUCED",
                      causal_supervisor_run=False, prediction_mode=selection["mode"])
        drive.pilot.write(output / "RESULT.json", result)
    except Exception as exc:
        if vehicle is not None and vehicle.rows:
            vehicle.finish()
        drive.pilot.write(output / "FAILURE.json", {
            "stage": branch_stage, "error": str(exc), "error_type": type(exc).__name__,
            "actual_native": vehicle.count if vehicle is not None else 0,
            "recorded_native": len(vehicle.rows) if vehicle is not None else 0, "formal_task": False,
        })
        raise


def main():
    assert os.sched_getaffinity(0) == {2}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("visible_crossing_A", "visible_crossing_B"))
    name = parser.parse_args().task
    source = read(OUT / "SOURCE_READBACK.json")
    for path, sha in source["files"].items():
        assert drive.pilot.sha(ROOT / path) == sha, path
    frozen = read(OUT / "SCREEN.json")
    case = next(row for row in frozen["cases"] if row["task"] == name)
    assert frozen["physical_steps"] == 0 and not frozen["formal_task"]
    selection = case["selected"]
    assert selection["geometry"]["passes"] and selection["legal_full_stop"]
    assert drive.pilot.sha(OUT / f"{name}_BRAKE_PREDICTION.npz") == selection["prediction_sha256"]
    task = read(REFERENCE / "TASKS.json")["tasks"][name]
    assert task["dynamic"] and task["stop_native"] == 2200
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for path, sha in case["source_sha256"].items():
            assert drive.pilot.sha(ROOT / path) == sha, path
        drive_branch(task, selection, REFERENCE / name / "REFERENCE/drive",
                     OUT / name / "BRAKE/drive", source)


if __name__ == "__main__":
    main()
