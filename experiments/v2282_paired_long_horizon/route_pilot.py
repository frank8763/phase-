"""RPP development run using a fixed, geometry-checked public route."""
import argparse
import ctypes
import fcntl
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from types import FunctionType

import numpy as np

from prepare_route import GRID, KNOWN, OUT, PARAMS, ROOT, sha, task_definition

HERE = Path(__file__).resolve().parent
OLD = ROOT / "experiments/v2281_strong_common_comparison"
BRIDGE = ROOT / "runs/v2281_strong_common_comparison/libphase_rpp_sync_v3.so"
ROS = ROOT / "runs/v856_nav2_foundation/rootfs/opt/ros/jazzy"
RUN_LIMIT = 24000
STOP = 2200


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write(path, record):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    temp.replace(path)


def source_identity(route_path):
    return {"route_sha256": sha(route_path), "bridge_sha256": sha(BRIDGE),
            "pilot_sha256": sha(Path(__file__))}


def create_vehicle(directory, task):
    # Use the legacy path aliases supplied by run_phase.sh. Bind the original
    # write guard to this attempt because Vehicle updates B.OUT after reset.
    legacy = Path("/opt/phase-user/catkin_ws/src/mk-mini")
    assert Path.cwd() == legacy and os.environ["PHASE_REPO"] == str(ROOT)
    sys.path[:0] = [str(legacy / "experiments/phase_rpccr_p0b64_v1"),
                    str(ROOT / "experiments/v858_nav2_verified"), str(OLD)]
    os.environ.update({
        "PHASE_COURSE_PHASE": str(task["phase"]),
        "PHASE_FIELD_CASE": task["case_id"],
        "PHASE_TASK_START_XY": json.dumps(task["start_xy"]),
        "PHASE_TASK_START_YAW": str(task["start_yaw"]),
    })
    from action_snapshot_worker import B
    guard = B.write_guard
    B.write_guard = FunctionType(guard.__code__, dict(guard.__globals__, OUT=directory))
    from vehicle import Vehicle

    vehicle = Vehicle(directory / "vehicle", task["case_id"], task["seed"], dynamic=True)
    body = vehicle.body()
    assert vehicle.count == vehicle.d.time == 0
    assert math.dist(body[:2], task["start_xy"]) <= 1e-8
    assert abs(math.remainder(body[2] - task["start_yaw"], math.tau)) <= 1e-8
    assert vehicle.actor.config["phase_rad"] == task["phase"]
    assert vehicle.known == json.loads(KNOWN.read_text())
    return vehicle


class Solver:
    def __init__(self, path):
        frontend = load("phase_rpp_route_frontend",
                        ROOT / "experiments/v1966_rpp_current_interface/current_map.py")
        self.frontend = frontend.Frontend(np, public_sha256=sha(GRID), parameter_sha256=sha(PARAMS))
        self.path = np.ascontiguousarray(path, dtype=np.float64)
        self.double = ctypes.POINTER(ctypes.c_double)
        self.byte = ctypes.POINTER(ctypes.c_ubyte)
        self.lib = ctypes.CDLL(str(BRIDGE), mode=ctypes.RTLD_GLOBAL)
        self.lib.phase_rpp_create.argtypes = []
        self.lib.phase_rpp_create.restype = ctypes.c_void_p
        self.lib.phase_rpp_solve.argtypes = [
            ctypes.c_void_p, ctypes.c_longlong, self.double, self.double, ctypes.c_int,
            self.byte, ctypes.c_int, ctypes.c_int, ctypes.c_double, ctypes.c_double,
            ctypes.c_double, self.double, ctypes.c_int, self.double,
        ]
        self.lib.phase_rpp_solve.restype = ctypes.c_int
        self.lib.phase_rpp_destroy_impl.argtypes = [ctypes.c_void_p]
        self.lib.phase_rpp_destroy_impl.restype = None
        self.lib.phase_rpp_error.argtypes = [ctypes.c_char_p, ctypes.c_int]
        self.lib.phase_rpp_error.restype = ctypes.c_int
        self.handle = self.lib.phase_rpp_create()
        if not self.handle:
            raise RuntimeError(self.error())

    def error(self):
        message = ctypes.create_string_buffer(2048)
        self.lib.phase_rpp_error(message, len(message))
        return message.value.decode(errors="replace")

    def solve(self, vehicle, goal):
        scan = vehicle.scan()
        assert scan["native_tick"] == vehicle.count
        body = list(vehicle.body())
        public_scan = {key: scan[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")}
        receipt = {"body": body, "scan": public_scan}
        digest = self.frontend_digest(receipt)
        request = {
            **receipt, "schema": "PHASE_CURRENT_SOLVER_INPUT_V1",
            "run_id": "v2282-rpp-route-common-02", "method": "RPP",
            "native_tick": vehicle.count, "sim_time": float(vehicle.d.time),
            "goal_xy": goal, "public_route": self.path[:, :2].tolist(),
            "steering": vehicle.d.qpos[[7, 9]].tolist(),
            "controller_memory": {"last": vehicle.adapter.last.tolist(), "integral": vehicle.adapter.integral},
            "measurement_source_packet_sha256": digest,
            "motion_class_prior_only": True, "physical_authority": False,
        }
        grid = self.frontend.build(request)
        footprint = np.ascontiguousarray(grid["footprint_xy"], dtype=np.float64)
        pose = np.ascontiguousarray(grid["rear_pose_speed"], dtype=np.float64)
        cells = np.ascontiguousarray(grid["cells"], dtype=np.uint8)
        out = np.full(2, np.nan)
        code = self.lib.phase_rpp_solve(
            self.handle, vehicle.count, pose.ctypes.data_as(self.double),
            self.path.ctypes.data_as(self.double), len(self.path),
            cells.ctypes.data_as(self.byte), grid["width"], grid["height"],
            grid["resolution"], *grid["origin"], footprint.ctypes.data_as(self.double),
            len(footprint), out.ctypes.data_as(self.double),
        )
        if code:
            raise RuntimeError(f"RPP_REFUSED:{self.error()}")
        v, w = out.tolist()
        if not (np.isfinite(out).all() and -1e-12 <= v <= 0.1 and abs(w) <= abs(v) / 1.32 + 1e-12):
            raise RuntimeError("RPP_COMMAND_OUTSIDE_DECLARED_FORWARD_DOMAIN")
        return v, w, {"native_tick": vehicle.count, **receipt, "command": [v, w],
                      "receipt_sha256": digest, "rear_pose": pose.tolist(),
                      "costmap_sha256": hashlib.sha256(cells.tobytes()).hexdigest()}

    @staticmethod
    def frontend_digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                        allow_nan=False).encode()).hexdigest()

    def close(self):
        self.lib.phase_rpp_destroy_impl(self.handle)


def run(attempt, route_path, entry_only):
    assert os.sched_getaffinity(0) == {2}
    route = json.loads(route_path.read_text())
    for name, digest in route["source_sha256"].items():
        assert sha(ROOT / name) == digest
    assert route["frame"] == "rear_axle" and route["continuous_static_clearance_lower_m"] >= 0.22
    task = task_definition()
    assert route["task_id"] == task["task_id"]
    identity = source_identity(route_path)
    remote = json.loads((OUT / "SOURCE_READBACK.json").read_text())
    for name, digest in remote["files"].items():
        assert sha(ROOT / name) == digest
    assert remote["files"][str(route_path.relative_to(ROOT))] == identity["route_sha256"]
    assert remote["files"][str(Path(__file__).relative_to(ROOT))] == identity["pilot_sha256"]
    assert remote["files"][str(BRIDGE.relative_to(ROOT))] == identity["bridge_sha256"]
    identity["source_commit"] = remote["commit"]
    if not entry_only:
        gate = json.loads((OUT / "entry/RESULT.json").read_text())
        assert gate["passed"] and gate["native_steps"] == 0 and gate["identity"] == identity
    attempt.mkdir(exist_ok=False)
    vehicle = create_vehicle(attempt, task)
    solver = Solver(route["path"])
    goal = task["goal_xy"]
    try:
        if entry_only:
            _, _, receipt = solver.solve(vehicle, goal)
            write(attempt / "RESULT.json", {"passed": True, "native_steps": vehicle.count,
                                           "identity": identity, "first_reply": receipt})
            return 0
        with (attempt / "REPLIES.jsonl").open("x", buffering=1) as journal:
            while vehicle.count < RUN_LIMIT and math.dist(vehicle.body()[:2], goal) > 0.37:
                v, w, reply = solver.solve(vehicle, goal)
                journal.write(json.dumps(reply, allow_nan=False) + "\n")
                for _ in range(5):
                    vehicle.step(v, w, False)
                if vehicle.count % 500 == 0:
                    write(attempt / "PROGRESS.json", {"normal_native": vehicle.count,
                          "goal_distance_m": math.dist(vehicle.body()[:2], goal)})
        normal = vehicle.count
        for _ in range(STOP):
            vehicle.step(0.0, 0.0, False)
        summary = vehicle.finish()
        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        write(attempt / "REPLAY.json", replay)
        write(attempt / "SOURCE_MANIFEST.json", {"identity": identity, "remote_source_barrier": True})
        write(attempt / "CAPABILITY_SUMMARY.json", {
            "method": "RPP", "actual_native": vehicle.count, "recorded_native": len(vehicle.rows),
            "normal_native": normal, "stop_native": STOP, "bad_contacts": summary["bad_contacts"],
            "minimum_clearance_m": summary["minimum_actual_clearance_m"],
            "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": normal // 5,
        })
        subprocess.run([sys.executable, "-B", str(OLD / "independent_audit.py"), str(attempt), "RPP"],
                       cwd=ROOT, check=True)
        reached = summary["goal_distance_m"] <= 0.45 and summary["final_translation_speed_m_s"] <= 0.03
        write(attempt / "RESULT.json", {
            "method": "RPP", "formal_task": False, "diagnostic_arrival": reached,
            "normal_native": normal, "stop_native": STOP, "identity": identity,
            "heading_error_rad": abs(math.remainder(vehicle.body()[2] - task["goal_yaw"], math.tau)),
            **summary,
        })
        return 0
    except Exception as error:
        if vehicle.rows and not (vehicle.out / "NATIVE_TRACE.npz").exists():
            vehicle.finish()
        write(attempt / "FAILURE.json", {"error": str(error), "formal_task": False,
              "actual_native": vehicle.count, "recorded_native": len(vehicle.rows)})
        raise
    finally:
        solver.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entry-only", action="store_true")
    args = parser.parse_args()
    out = OUT / ("entry" if args.entry_only else "drive")
    assert str(ROS / "lib") in os.environ.get("LD_LIBRARY_PATH", "").split(":")
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return run(out, OUT / "PUBLIC_ROUTE.json", args.entry_only)


if __name__ == "__main__":
    raise SystemExit(main())
