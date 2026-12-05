"""Dispatch the unchanged static runner or check its original saved-frame callbacks."""
import fcntl
import importlib.util
import json
import math
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2397_vertical_source_continuation"
NORTH, SOUTH = "north_south_full_pose", "south_north_full_pose"


def load_aligned():
    path = ROOT / "experiments/v2330_static_terminal_alignment/run_aligned.py"
    spec = importlib.util.spec_from_file_location("phase_v2397_aligned", path)
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    entry.OUT = OUT
    return entry


class SavedVehicle:
    def __init__(self, row):
        self.count = row["native_tick"]
        self._body = row["body"]
        self._scan = row["receipt"]

    def scan(self):
        return self._scan

    def body(self):
        return self._body


def preflight(entry):
    assert os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    host_net = int(os.environ["PHASE_HOST_NET_INODE"])
    assert Path("/proc/self/ns/net").stat().st_ino != host_net
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        source = entry.paired.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, expected in source.items():
            assert entry.drive.pilot.sha(ROOT / name) == expected, name
        task = entry.paired.read(OUT / "TASKS.json")["tasks"][NORTH]
        first = entry.paired.read(OUT / "FIRST_PACKET.json")
        assert first["native_tick"] == first["receipt"]["native_tick"] == 0
        vehicle = SavedVehicle(first)
        results = {}
        for method in ("DWA", "MPPI"):
            solver = entry.drive.build_solver(method, task, vehicle, OUT, source)
            try:
                if method == "DWA":
                    solver = entry.entry.global_run.RouteDWA(task, solver)
                try:
                    v, w, receipt = solver.solve(vehicle, task["goal_xy"])
                except RuntimeError as error:
                    if str(error) not in entry.drive.COLLISION:
                        raise
                    results[method] = {"status": "registered_refusal", "reason": str(error)}
                else:
                    assert math.isfinite(v) and math.isfinite(w)
                    results[method] = {"status": "returned", "command": [v, w], "receipt": receipt}
            finally:
                entry.drive.close_solver(solver)
        with (OUT / "CALLBACKS.json").open("x") as stream:
            json.dump({"passed": True, "new_physical_steps": 0, "callbacks": results},
                      stream, indent=2, allow_nan=False)
            stream.write("\n")


def main():
    entry = load_aligned()
    label, operation = sys.argv[1:]
    task = label.replace("-", "_")
    if task == NORTH and operation == "callbacks":
        preflight(entry)
        return
    method, _, stage = operation.rpartition("-")
    assert stage in {"drive", "audit"}
    assert (task == NORTH and method == "MPPI") or (task == SOUTH and method in entry.METHODS)
    sys.argv[1:] = [stage, task, method]
    entry.main()


if __name__ == "__main__":
    main()
