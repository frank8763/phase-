"""Maintain one original seeded MPPI handle across an episode's requests."""

import ctypes as ct
import json
import math
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2862_confirmation_g2_d101_mppi import native
from experiments.v2855_confirmation_offline_runtime_adapters.mppi_seed import seed_before_constructor, seed_row

PREFIX = "PHASE_MPPI_SESSION "
FIELDS = {"tick", "pose", "route", "cells", "origin", "footprint"}
GRID_SIZE = 120
GRID_CELLS = GRID_SIZE**2
MAX_DECISIONS = 24
START_TICK = 2200
LATEST_DECISION_TICK = START_TICK + 24000 + 4 * 500


def finite_row(row, size):
    return (isinstance(row, list) and len(row) == size
            and all(type(value) in (int, float) and math.isfinite(value) for value in row))


def verify_query(request, previous_tick):
    if not isinstance(request, dict) or set(request) != FIELDS:
        raise ValueError("Unexpected MPPI request fields")
    tick, route, cells, footprint = (request[key] for key in ("tick", "route", "cells", "footprint"))
    if type(tick) is not int or tick % 5 or not START_TICK <= tick <= LATEST_DECISION_TICK or tick <= previous_tick:
        raise ValueError("MPPI query is not at a new public decision tick")
    if not finite_row(request["pose"], 5) or not finite_row(request["origin"], 2):
        raise ValueError("Invalid rear pose, velocity or costmap origin")
    if not isinstance(route, list) or not 2 <= len(route) <= 2001 or not all(
            finite_row(row, 3) for row in route):
        raise ValueError("Invalid common rear-axle route")
    if not isinstance(cells, list) or len(cells) != GRID_CELLS or not all(
            type(value) is int and 0 <= value <= 255 for value in cells):
        raise ValueError("Invalid controller costmap")
    if not isinstance(footprint, list) or len(footprint) != 36 or not all(
            finite_row(row, 2) for row in footprint):
        raise ValueError("Invalid common footprint")
    return tick


def initialize_library(registered):
    if os.sched_getaffinity(0) != {2} or not os.statvfs(ROOT / "runs").f_flag & os.ST_RDONLY:
        raise RuntimeError("MPPI peer requires the isolated CPU2 readonly mount")
    sampler = ct.CDLL(str(native.SAMPLER), mode=os.RTLD_NOW | os.RTLD_NOLOAD)
    address = lambda lib: ct.cast(getattr(lib, native.COHERENT_SYMBOL), ct.c_void_p).value
    if address(sampler) != address(ct.CDLL(None)):
        raise RuntimeError("The qualified coherent sampler is not interposed")
    core_path = Path("/opt/ros/jazzy/lib/libmppi_controller.so")
    if core_path.read_bytes() != native.CORE.read_bytes():
        raise RuntimeError("The mounted MPPI core differs from the frozen core")
    core = ct.CDLL(str(core_path), mode=ct.RTLD_GLOBAL)
    helper = ct.CDLL(str(ROOT / native.RNG_HELPER))
    seed = seed_before_constructor(core, helper, registered, constructor_count=0)
    lib = ct.CDLL(str(native.BRIDGE), mode=ct.RTLD_GLOBAL)
    lib.phase_mppi_create.argtypes = []
    lib.phase_mppi_create.restype = ct.c_void_p
    lib.phase_mppi_destroy_impl.argtypes = [ct.c_void_p]
    lib.phase_mppi_destroy_impl.restype = None
    lib.phase_mppi_solve.argtypes = [
        ct.c_void_p, ct.c_longlong, native.DOUBLE, native.DOUBLE, ct.c_int, native.BYTE,
        ct.c_int, ct.c_int, ct.c_double, ct.c_double, ct.c_double, native.DOUBLE, ct.c_int, native.DOUBLE,
    ]
    lib.phase_mppi_solve.restype = ct.c_int
    lib.phase_mppi_call_count.argtypes = [ct.c_void_p]
    lib.phase_mppi_call_count.restype = ct.c_ulonglong
    lib.phase_mppi_error.argtypes = [ct.POINTER(ct.c_char), ct.c_int]
    lib.phase_mppi_error.restype = ct.c_int
    return lib, seed


class Session:
    """Own the scoped native handle and continuation clock."""

    def __init__(self, registered, load=initialize_library):
        if (not isinstance(registered, dict) or not isinstance(registered.get("layout_id"), str)
                or registered != seed_row(registered["layout_id"])):
            raise ValueError("Invalid episode seed")
        self.lib, self.seed = load(registered)
        self.handle = self.lib.phase_mppi_create()
        if not self.handle:
            raise RuntimeError(self.error_text())
        self.last_tick = START_TICK - 1
        self.attempted = 0
        self.poisoned = False

    def error_text(self):
        message = ct.create_string_buffer(2048)
        self.lib.phase_mppi_error(message, len(message))
        return message.value.decode(errors="replace")

    def solve(self, request):
        if self.handle is None or self.poisoned or self.attempted >= MAX_DECISIONS:
            raise RuntimeError("MPPI session is closed, failed or exhausted")
        tick = verify_query(request, self.last_tick)
        path, footprint = request["route"], request["footprint"]
        pose = (ct.c_double * 5)(*request["pose"])
        route = (ct.c_double * (len(path) * 3))(*(value for row in path for value in row))
        points = (ct.c_double * (len(footprint) * 2))(*(value for row in footprint for value in row))
        grid = (ct.c_ubyte * GRID_CELLS)(*request["cells"])
        command = (ct.c_double * 2)(math.nan, math.nan)
        before = self.lib.phase_mppi_call_count(self.handle)
        self.last_tick = tick
        self.attempted += 1
        code = self.lib.phase_mppi_solve(self.handle, tick, pose, route, len(path), grid,
                                         GRID_SIZE, GRID_SIZE, .05, *request["origin"], points,
                                         len(footprint), command)
        count = self.lib.phase_mppi_call_count(self.handle)
        if count not in (before, before + 1) or (code == 0 and count != before + 1):
            self.poisoned = True
            raise RuntimeError("Native MPPI call counter is inconsistent")
        self.poisoned = code != 0 or not all(map(math.isfinite, command))
        if code == 0 and self.poisoned:
            raise RuntimeError("Successful MPPI call returned a nonfinite command")
        return {"tick": tick, "status": code, "command": list(command) if code == 0 else None,
                "error": self.error_text() if code else None, "solver_calls": count - before,
                "episode_solver_calls": count, "episode_attempts": self.attempted}

    def close(self):
        if self.handle is not None:
            handle, self.handle = self.handle, None
            self.lib.phase_mppi_destroy_impl(handle)


def serve(stream, emit, load=initialize_library):
    startup = json.loads(next(stream))
    if set(startup) != {"seed"}:
        raise ValueError("Expected only the registered episode seed")
    session = Session(startup["seed"], load=load)
    try:
        emit({"status": "ready", "seed": session.seed})
        for line in stream:
            emit(session.solve(json.loads(line)))
    finally:
        session.close()


if __name__ == "__main__":
    serve(sys.stdin, lambda row: print(PREFIX + json.dumps(row, allow_nan=False), flush=True))
