"""Use the first preregistered causal restart receipt to make one physical pulse."""
import argparse
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

from settings import BRAKE, OUT, ROOT, SPEED, load, read, sha

HERE = Path(__file__).resolve().parent
PRIOR = load("v2305_physical_brake", ROOT / "experiments/v2305_crossing_brake/branch.py")


def run(task, row, source, prediction):
    name = row["case"]
    native = row["selected"]["native_tick"]
    proof = row["selected"]["hypotheses"]["RESUME"]["transverse"]
    reference = BRAKE / name / "REFERENCE/drive"
    output = OUT / name / "RESUME/drive"
    output.mkdir(parents=True, exist_ok=False)
    vehicle = None
    stage = "INITIALIZATION"
    try:
        scene = PRIOR.bind_scene(task)
        vehicle = PRIOR.drive.pilot.create_vehicle(output, task)
        assert type(vehicle.actor) is scene.Actor
        setup = read(vehicle.out / "SETUP.json")
        assert setup["model_sha256"] == read(reference / "vehicle/SETUP.json")["model_sha256"]
        with np.load(reference / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as saved:
            assert np.array_equal(vehicle.initial, saved["state"])
        stage = "EXACT_PREFIX"
        commands = read(reference / "vehicle/BODY_COMMANDS.json")
        observations = PRIOR.read_gzip(reference / "vehicle/SENSORS.json.gz")
        contacts = PRIOR.read_gzip(reference / "vehicle/CONTACTS.json.gz")
        assert [list(value) for value in vehicle.contacts[0]] == contacts[0]
        with np.load(reference / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as old:
            prefix = {field: old[field][:native] for field in PRIOR.FIELDS + ("time",)}
        for index, command in enumerate(commands[:native]):
            if index % 5 == 0:
                assert vehicle.scan() == observations[index//5]
            vehicle.step(command[1], command[2], command[5])
            assert all(np.array_equal(vehicle.rows[-1][name], prefix[name][index])
                       for name in PRIOR.FIELDS + ("time",)), index
            assert [list(value) for value in vehicle.contacts[-1]] == contacts[index+1], index
        receipt = vehicle.scan()
        assert receipt == observations[native//5] and native == vehicle.count
        assert receipt["time"] == row["selected"]["latest_measured_scan_time"]
        root = vehicle.body()
        assert math.hypot(*vehicle.d.qvel[:2]) <= .03 and abs(root[4]) <= .03
        PRIOR.drive.pilot.write(output / "RESUME_ROOT.json", {
            "native_tick": native, "body": root, "exact_prefix": True,
            "physical_pulse_native": 50, "physical_stop_native": 2200,
            "causal_candidate": [SPEED, 0.], "prediction_lower_m": proof["lower_m"],
            "original_prefix_is_replayed_history": True,
        })
        stage = "PULSE_AND_COMPLETE_STOP"
        for index in range(2250):
            if index and index % 5 == 0:
                vehicle.scan()
            vehicle.step(SPEED if index < 50 else 0., 0., False)
        result = vehicle.finish()
        assert vehicle.count == native + 2250
        stage = "REPLAY_AND_AUDIT"
        from qualify_capability import replay_capability

        write = PRIOR.drive.pilot.write
        write(output / "REPLAY.json", replay_capability(vehicle))
        write(output / "SOURCE_MANIFEST.json", {
            "remote_source_barrier": True, "task": name,
            "commit": source["commit"], "readback_sha256": sha(OUT / "SOURCE_READBACK.json")})
        write(output / "CAPABILITY_SUMMARY.json", {
            "method": "RESUME", "actual_native": vehicle.count, "recorded_native": len(vehicle.rows),
            "normal_native": native+50, "stop_native": 2200, "bad_contacts": result["bad_contacts"],
            "minimum_clearance_m": result["minimum_actual_clearance_m"],
            "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": 0,
        })
        auditor = ROOT / "experiments/v2281_strong_common_comparison/independent_audit.py"
        subprocess.run([sys.executable, "-B", str(auditor), str(output), "RESUME"], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"),
                        str(output), str(reference), str(prediction)], check=True)
        result.update(method="RESUME", task=name, formal_task=False, history_native=native,
                      forward_native=50, stop_native=2200,
                      forward_advance_pass=read(output / "RESUME_AUDIT.json")["forward_advance_pass"],
                      original_prefix_is_replayed_history=True)
        write(output / "RESULT.json", result)
    except Exception as exc:
        if vehicle is not None and vehicle.rows:
            vehicle.finish()
        PRIOR.drive.pilot.write(output / "FAILURE.json", {
            "stage": stage, "error": str(exc), "error_type": type(exc).__name__,
            "actual_native": vehicle.count if vehicle is not None else 0,
            "recorded_native": len(vehicle.rows) if vehicle is not None else 0, "formal_task": False,
        })
        raise


def main():
    assert os.sched_getaffinity(0) == {2}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("visible_crossing_A", "visible_crossing_B"))
    name = parser.parse_args().task
    row = next(row for row in read(OUT / "QUALIFY.json")["courses"] if row["case"] == name)
    assert row["selected"]["physical_admission"]
    source = read(OUT / "SOURCE_READBACK.json")
    prediction = OUT / f"{name}_RESUME_PREDICTION.npz"
    assert sha(prediction) == row["selected"]["prediction_sha256"]
    prior_inputs = read(BRAKE / "SOURCE_READBACK.json")["files"]
    old_task = read(ROOT / "runs/v2299_visible_crossing_reference/TASKS.json")["tasks"][name]
    assert old_task["dynamic"] and old_task["stop_native"] == 2200
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for path, trusted_sha in (prior_inputs | source["files"] | row["input_sha256"]).items():
            assert sha(ROOT / path) == trusted_sha, path
        assert not (OUT / name).exists()
        run(old_task, row, source, prediction)


if __name__ == "__main__":
    main()
