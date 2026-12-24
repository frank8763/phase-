"""Execute one frozen narrow-course method through the shared static driver."""
import argparse
import fcntl
from functools import partial
import gzip
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2303_narrow_four_methods"
REFERENCE = ROOT / "runs/v2292_narrow_development"
sys.path.insert(0, str(ROOT / "experiments/v2291_comparison_development"))
import drive


def read(path):
    return json.loads(path.read_text())


def first_scan(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)[0]


def run(task, method, manifest):
    ref = REFERENCE / task["task_id"] / "REFERENCE/drive"
    output = OUT / task["task_id"] / method / "drive"
    reference_scan = first_scan(ref / "vehicle/SENSORS.json.gz")
    original_create = drive.create_vehicle
    compare_reference = drive.check_reference

    def create_paired(directory, definition):
        # Check the original full native initial state before any control.
        try:
            vehicle = original_create(directory, definition)
            drive.OUT = REFERENCE
            compare_reference(definition, vehicle)
            original_scan = vehicle.scan

            def paired_scan():
                packet = original_scan()
                if vehicle.count == 0 and packet != reference_scan:
                    raise RuntimeError("INITIAL_CAUSAL_SENSOR_PAIR_MISMATCH")
                return packet

            vehicle.scan = paired_scan
            return vehicle
        except Exception as error:
            drive.pilot.write(directory / "FAILURE.json", {
                "stage": "INITIALIZATION_OR_PAIRING", "error": str(error),
                "error_type": type(error).__name__, "actual_native": 0, "recorded_native": 0,
                "formal_task": False,
            })
            raise
        finally:
            drive.OUT = OUT

    drive.OUT = OUT
    drive.create_vehicle = create_paired
    drive.check_reference = lambda definition, vehicle: None  # Already checked inside initialization.
    if method == "DWA":
        class AlignedDWA(drive.DWA):
            def __init__(self, source):
                super().__init__(source)
                self.config = read(ROOT / "runs/v2294_aligned_curvature/DWA_CONFIG.json")

        drive.DWA = AlignedDWA
    elif method == "RP-CCR":
        sys.path.insert(0, str(ROOT / "experiments/v2296_rpccr_pose_goal"))
        import rpccr_pose

        binary = read(ROOT / "runs/v2296_rpccr_pose_goal/REGRESSION.json")
        assert drive.pilot.sha(ROOT / binary["binary_path"]) == binary["binary_sha256"]
        sys.modules["rpccr_planner"] = SimpleNamespace(
            construct=partial(rpccr_pose.construct, goal_yaw=task["goal_yaw"]))

    try:
        drive.run(task, method, manifest["files"])
    finally:
        scan_file = output / "vehicle/SENSORS.json.gz"
        if scan_file.is_file():
            with gzip.open(scan_file, "rt") as stream:
                scans = json.load(stream)
            paired = bool(scans and scans[0] == reference_scan)
            drive.pilot.write(output / "PAIR_AUDIT.json", {
                "passed": paired, "first_sensor_exact": paired, "native_initial_state_exact": True,
                "model_sha256_exact": True, "sensor_packets": len(scans), "formal_task": False,
            })


def main():
    assert os.sched_getaffinity(0) == {2}
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = read(OUT / "TASKS.json")["tasks"]
    parser.add_argument("task", choices=tuple(tasks))
    parser.add_argument("method", choices=tuple(name for name in drive.METHODS if name != "REFERENCE"))
    args = parser.parse_args()
    task = tasks[args.task]
    assert task["normal_native_cap"] == 5000 and task["stop_native"] == 2200 and not task["dynamic"]
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert not (OUT / args.task / args.method).exists()
        manifest = read(OUT / "SOURCE_READBACK.json")
        for name, expected in manifest["files"].items():
            assert drive.pilot.sha(ROOT / name) == expected, name
        for name, expected in read(OUT / "PAIRED_INPUTS.json")[args.task]["local_inputs"].items():
            assert drive.pilot.sha(ROOT / name) == expected, name
        run(task, args.method, manifest)


if __name__ == "__main__":
    main()
