"""Execute a globally matched static reference or candidate."""
import argparse
import fcntl
from functools import partial
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2323_global_static_pair"
entry = ROOT / "experiments/v2322_static_paired_validation/run.py"
spec = importlib.util.spec_from_file_location("phase_v2322_entry", entry)
static = importlib.util.module_from_spec(spec)
spec.loader.exec_module(static)
paired, drive = static.paired, static.drive
METHODS = ("REFERENCE", "RP-CCR", "RP-CCR-MARGIN", "RPP", "DWA", "MPPI")


def load_margin():
    build = paired.read(OUT / "MARGIN_BUILD.json")
    assert drive.pilot.sha(ROOT / build["binary_path"]) == build["binary_sha256"]
    spec = importlib.util.spec_from_file_location("phase_global_margin", HERE / "rpccr_margin.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RouteDWA:
    """Give the unchanged local proposal the same public route as other trackers."""

    def __init__(self, task, solver):
        self.solver = solver
        rear = np.asarray(task["path"])
        self.centers = rear[:, :2] + .3 * np.column_stack((np.cos(rear[:, 2]), np.sin(rear[:, 2])))
        self.arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(self.centers, axis=0), axis=1))]
        self.cursor = 0

    def solve(self, vehicle, goal):
        xy = np.asarray(vehicle.body()[:2])
        nearby = self.centers[self.cursor:self.cursor + 45]
        self.cursor += int(np.argmin(np.linalg.norm(nearby - xy, axis=1)))
        index = int(np.searchsorted(self.arc, self.arc[self.cursor] + .65))
        target = self.centers[index].tolist() if index < len(self.arc) - 1 else goal
        v, w, evidence = self.solver.solve(vehicle, target)
        evidence["public_route_cursor"] = self.cursor
        evidence["public_subgoal_xy"] = target
        return v, w, evidence


def main():
    assert os.sched_getaffinity(0) == {2}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("preflight", "drive"))
    parser.add_argument("method", choices=METHODS)
    args = parser.parse_args()
    task = paired.read(OUT / "TASKS.json")["tasks"]["west_east_full"]
    assert not task["dynamic"] and task["start_goal_distance_m"] == 8
    assert task["normal_native_cap"] == 24000 and task["stop_native"] == 2200
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.stage == "preflight":
            if args.method == "RP-CCR-MARGIN":
                margin = load_margin()
                margin.library()
                print(json.dumps({"passed": True, "method": args.method, "physical_steps": 0,
                                  "isolated_network": os.stat("/proc/self/ns/net").st_ino !=
                                  int(os.environ["PHASE_HOST_NET_INODE"])}))
            else:
                if args.method in ("RPP", "MPPI"):
                    original_close = drive.close_solver

                    def close_after_worker_start(solver):
                        # The zero-step probe can otherwise stop the ROS worker before it spins.
                        time.sleep(.4)
                        original_close(solver)

                    drive.close_solver = close_after_worker_start
                static.preflight(task, args.method)
            return
        assert not (OUT / task["task_id"] / args.method).exists()
        source = paired.read(OUT / "SOURCE_READBACK.json")
        for name, expected in source["files"].items():
            assert drive.pilot.sha(ROOT / name) == expected, name
        drive.OUT = paired.OUT = paired.REFERENCE = OUT
        if args.method == "REFERENCE":
            drive.run(task, args.method, source["files"])
            return
        proof = paired.read(OUT / task["task_id"] / "PAIR_READBACK.json")
        for name, expected in proof["local_inputs"].items():
            assert drive.pilot.sha(ROOT / name) == expected, name
        build = drive.build_solver

        def build_global(method, task, vehicle, output, source):
            if method == "RP-CCR-MARGIN":
                planner = load_margin()
                sys.modules["rpccr_planner"] = SimpleNamespace(
                    construct=partial(planner.construct, goal_yaw=task["goal_yaw"]))
                return build("RP-CCR", task, vehicle, output, source)
            solver = build(method, task, vehicle, output, source)
            return RouteDWA(task, solver) if method == "DWA" else solver

        drive.build_solver = build_global
        paired.run(task, args.method, source)


if __name__ == "__main__":
    main()
