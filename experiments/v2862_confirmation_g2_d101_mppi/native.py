"""Resolve the registered native MPPI bridge and sample stream before one query."""

import ctypes as ct
import json
import math
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2855_confirmation_offline_runtime_adapters.mppi_seed import (
    RNG_HELPER, seed_before_constructor, seed_row,
)

SAMPLER = ROOT / "runs/v1319_mppi_coherent_sampling/libcoherent.so"
BRIDGE = ROOT / "runs/v2281_strong_common_comparison/libphase_mppi_sync_v3.so"
CORE = ROOT / "runs/v856_nav2_foundation/rootfs/opt/ros/jazzy/lib/libmppi_controller.so"
COHERENT_SYMBOL = "_ZNK4mppi9Optimizer21updateStateVelocitiesERNS_6models5StateE"
DOUBLE = ct.POINTER(ct.c_double)
BYTE = ct.POINTER(ct.c_ubyte)


def call(request):
    assert os.sched_getaffinity(0) == {2}
    assert os.statvfs(ROOT / "runs").f_flag & os.ST_RDONLY
    assert set(request) == {"tick", "pose", "route", "cells", "origin", "footprint", "seed"}
    assert request["tick"] == 2200 and request["seed"] == seed_row("D101")
    assert len(request["pose"]) == 5 and len(request["cells"]) == 14400
    assert len(request["footprint"]) == 36 and len(request["route"]) == 2001
    sampler = ct.CDLL(str(SAMPLER), mode=os.RTLD_NOW | os.RTLD_NOLOAD)
    address = lambda lib: ct.cast(getattr(lib, COHERENT_SYMBOL), ct.c_void_p).value
    assert address(sampler) == address(ct.CDLL(None))
    core = ct.CDLL(str(CORE), mode=ct.RTLD_GLOBAL)
    helper = ct.CDLL(str(ROOT / RNG_HELPER))
    seed = seed_before_constructor(core, helper, request["seed"], constructor_count=0)
    lib = ct.CDLL(str(BRIDGE), mode=ct.RTLD_GLOBAL)
    lib.phase_mppi_create.argtypes = []
    lib.phase_mppi_create.restype = ct.c_void_p
    lib.phase_mppi_solve.argtypes = [
        ct.c_void_p, ct.c_longlong, DOUBLE, DOUBLE, ct.c_int, BYTE,
        ct.c_int, ct.c_int, ct.c_double, ct.c_double, ct.c_double, DOUBLE, ct.c_int, DOUBLE,
    ]
    lib.phase_mppi_solve.restype = ct.c_int
    lib.phase_mppi_destroy_impl.argtypes = [ct.c_void_p]
    lib.phase_mppi_destroy_impl.restype = None
    lib.phase_mppi_error.argtypes = [ct.POINTER(ct.c_char), ct.c_int]
    lib.phase_mppi_error.restype = ct.c_int

    def error_text():
        message = ct.create_string_buffer(2048)
        lib.phase_mppi_error(message, len(message))
        return message.value.decode(errors="replace")

    handle = lib.phase_mppi_create()
    if not handle:
        raise RuntimeError(error_text())
    try:
        path, footprint = request["route"], request["footprint"]
        pose = (ct.c_double * 5)(*request["pose"])
        route = (ct.c_double * (len(path) * 3))(*(v for row in path for v in row))
        points = (ct.c_double * (len(footprint) * 2))(*(v for row in footprint for v in row))
        grid = (ct.c_ubyte * 14400)(*request["cells"])
        command = (ct.c_double * 2)(math.nan, math.nan)
        code = lib.phase_mppi_solve(handle, request["tick"], pose, route, len(path), grid,
                                    120, 120, .05, *request["origin"], points, len(footprint), command)
        return {"status": code, "command": list(command) if code == 0 and all(map(math.isfinite, command)) else None,
                "error": error_text() if code else None, "seed": seed, "coherent_interposition": True,
                "readonly_runs": True, "solver_calls": 1}
    finally:
        lib.phase_mppi_destroy_impl(handle)


if __name__ == "__main__":
    result = call(json.load(sys.stdin))
    print("PHASE_MPPI_RESULT " + json.dumps(result, allow_nan=False))
