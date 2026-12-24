"""Run one static reference or matched candidate in the isolated plant lane."""
import argparse
import fcntl
import importlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2322_static_paired_validation"
sys.path.insert(0, str(ROOT / "experiments/v2303_narrow_four_methods"))
import run as paired

drive = paired.drive
METHODS = ("REFERENCE", "RPP", "DWA", "MPPI", "RP-CCR")


def preflight(task, method):
    legacy = Path("/opt/phase-user/catkin_ws/src/mk-mini")
    assert Path.cwd() == legacy and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    sys.path[:0] = [str(legacy / "experiments/phase_rpccr_p0b64_v1"),
                    str(ROOT / "experiments/v858_nav2_verified"), str(drive.OLD)]
    for module in ("action_snapshot_worker", "vehicle", "qualify_capability", "independent_audit", "trace_audit"):
        importlib.import_module(module)
    if method == "RP-CCR":
        importlib.import_module("rpccr_bridge")
        sys.path.insert(0, str(ROOT / "experiments/v2296_rpccr_pose_goal"))
        import rpccr_pose
        regression = paired.read(ROOT / "runs/v2296_rpccr_pose_goal/REGRESSION.json")
        assert drive.pilot.sha(ROOT / regression["binary_path"]) == regression["binary_sha256"]
        assert callable(rpccr_pose.construct)
    else:
        solver = drive.build_solver(method, task, None, None, {})
        drive.close_solver(solver)
    print(json.dumps({"passed": True, "method": method, "physical_steps": 0,
                      "isolated_network": True, "cpu": 2}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("preflight", "drive"))
    tasks = paired.read(OUT / "TASKS.json")["tasks"]
    parser.add_argument("task", choices=tuple(tasks))
    parser.add_argument("method", choices=METHODS)
    args = parser.parse_args()
    assert os.sched_getaffinity(0) == {2}
    task = tasks[args.task]
    assert not task["dynamic"] and task["normal_native_cap"] == 5000 and task["stop_native"] == 2200
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.stage == "preflight":
            preflight(task, args.method)
            return
        assert not (OUT / args.task / args.method).exists()
        source = paired.read(OUT / "SOURCE_READBACK.json")
        for name, expected in source["files"].items():
            assert drive.pilot.sha(ROOT / name) == expected, name
        drive.OUT = paired.OUT = paired.REFERENCE = OUT
        if args.method == "REFERENCE":
            drive.run(task, args.method, source["files"])
        else:
            proof = paired.read(OUT / args.task / "PAIR_READBACK.json")
            for name, expected in proof["local_inputs"].items():
                assert drive.pilot.sha(ROOT / name) == expected, name
            paired.run(task, args.method, source)


if __name__ == "__main__":
    main()
