"""Test the registered MPPI ABI on frozen measured common_02 inputs."""
import ctypes as ct
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "runs/v2282_paired_long_horizon/route_repair_common_02"
V2286 = ROOT / "runs/v2286_rpp_plan_retention"
BINARY = ROOT / "runs/v2281_strong_common_comparison/libphase_mppi_sync_v3.so"
OUT = ROOT / "runs/v2289_mppi_shared_route_entry"
OVERLAY = ROOT / "runs/v931_deadband_consistent_mppi/install"
sys.path.insert(0, str(ROOT / "experiments/v2284_rpp_refusal_analysis"))
from diagnose import body, pilot

DOUBLE = ct.POINTER(ct.c_double)
BYTE = ct.POINTER(ct.c_ubyte)


class Solver:
    def __init__(self, waypoints):
        frontend = pilot.load("phase_mppi_shared_route",
            ROOT / "experiments/v2032_mppi_first_common_parallel/current_map.py")
        self.frontend = frontend.Frontend(np, public_sha256=frontend.sha(frontend.PUBLIC),
                                          parameter_sha256=frontend.sha(frontend.PARAMS))
        self.path = np.ascontiguousarray(waypoints, dtype=np.float64)
        # The wrapper resolves the registered plugin in the isolated AMENT overlay.
        self.lib = ct.CDLL(str(BINARY), mode=ct.RTLD_GLOBAL)
        self.lib.phase_mppi_create.restype = ct.c_void_p
        self.lib.phase_mppi_create.argtypes = []
        self.lib.phase_mppi_destroy_impl.restype = None
        self.lib.phase_mppi_destroy_impl.argtypes = [ct.c_void_p]
        self.lib.phase_mppi_error.argtypes = [ct.POINTER(ct.c_char), ct.c_int]
        self.lib.phase_mppi_error.restype = ct.c_int
        self.lib.phase_mppi_solve.argtypes = [
            ct.c_void_p, ct.c_longlong, DOUBLE, DOUBLE, ct.c_int, BYTE, ct.c_int,
            ct.c_int, ct.c_double, ct.c_double, ct.c_double, DOUBLE, ct.c_int, DOUBLE
        ]
        self.lib.phase_mppi_solve.restype = ct.c_int
        self.handle = self.lib.phase_mppi_create()
        if not self.handle:
            raise RuntimeError(self.error())

    def error(self):
        message = ct.create_string_buffer(2048)
        self.lib.phase_mppi_error(message, len(message))
        return message.value.decode(errors="replace")

    def call(self, state, scan, goal):
        digest = pilot.Solver.frontend_digest(dict(body=state, scan=scan))
        tick = scan["native_tick"]
        grid = self.frontend.build({
            "schema": "PHASE_CURRENT_SOLVER_INPUT_V1", "method": "MPPI", "run_id": "v2289-saved-entry",
            "native_tick": tick, "sim_time": scan["time"], "body": state, "scan": scan,
            "steering": [], "controller_memory": {}, "goal_xy": goal,
            "public_route": self.path[:, :2].tolist(), "measurement_source_packet_sha256": digest,
            "motion_class_prior_only": True, "physical_authority": False,
        })
        pose = np.ascontiguousarray(grid["rear_pose_speed"], dtype=np.float64)
        cells = np.ascontiguousarray(grid["cells"], dtype=np.uint8)
        footprint = np.ascontiguousarray(grid["footprint_xy"], dtype=np.float64)
        command = np.full(2, np.nan)
        code = self.lib.phase_mppi_solve(
            self.handle, tick, pose.ctypes.data_as(DOUBLE), self.path.ctypes.data_as(DOUBLE),
            len(self.path), cells.ctypes.data_as(BYTE), grid["width"], grid["height"],
            grid["resolution"], *grid["origin"], footprint.ctypes.data_as(DOUBLE), len(footprint),
            command.ctypes.data_as(DOUBLE)
        )
        valid = code == 0 and np.isfinite(command).all()
        in_domain = valid and (
            0.0 <= command[0] <= 0.10000001 and abs(command[1]) <= command[0] / 1.32 + 1e-8
        )
        return {"tick": tick, "status": code, "error": self.error() if code else None,
                "receipt_sha256": digest, "costmap_sha256": hashlib.sha256(cells.tobytes()).hexdigest(),
                "command": command.tolist() if valid else None, "forward_domain": bool(in_domain)}

    def close(self):
        self.lib.phase_mppi_destroy_impl(self.handle)


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert str(OVERLAY) in os.environ["AMENT_PREFIX_PATH"].split(":")
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check()


def check():
    path = np.asarray(json.loads((PILOT / "PUBLIC_ROUTE.json").read_text())["path"])
    start = json.loads((PILOT / "entry/RESULT.json").read_text())["first_reply"]
    final = json.loads((ROOT / "runs/v2288_rpp_terminal_refusal/RESULT.json").read_text())
    goal = pilot.task_definition()["goal_xy"]
    with (V2286 / "drive/DECISIONS.jsonl").open() as journal:
        last = json.loads(list(journal)[-1])["scan"]
    t = last["native_tick"]
    assert t == final["tick"]
    with np.load(V2286 / "drive/vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        state = body(trace["qpos"][t - 1], trace["qvel"][t - 1])
    suffix = path[final["suffix_start"]:]
    study = [
        ("initial", path, start["body"], start["scan"], start["costmap_sha256"]),
        ("stopped_suffix", suffix, state, {key:last[key] for key in start["scan"]},
         final["variants"]["nearby_suffix_measured"]["costmap_sha256"]),
    ]
    results = {}
    for label, reference, state, scan, expected in study:
        try:
            solver = Solver(reference)
            try:
                results[label] = solver.call(state, scan, goal)
                assert results[label]["costmap_sha256"] == expected
            finally:
                solver.close()
        except RuntimeError as error:
            results[label] = {"constructor_or_interface_error": str(error)}
    proof = {
        "binary_sha256": pilot.sha(BINARY),
        "plugin_sha256": pilot.sha(OVERLAY / "lib/libphase_deadband_mppi.so"),
        "new_physical_steps": 0, "formal_task": False, "results": results,
    }
    with (OUT / "RESULT.json").open("x") as stream:
        json.dump(proof, stream, indent=2, allow_nan=False)
    print(json.dumps(proof))


if __name__ == "__main__":
    main()
