"""Check one persistent original MPPI session on two saved measured roots."""

from contextlib import ExitStack
import fcntl
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path

import numpy as np

from client import Client
from peer import ROOT, HERE, seed_row
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget
from experiments.v2884_confirmation_g3_episode_contract.episode import route_cursor

OUT = ROOT / "runs" / HERE.name
ANCHOR = ROOT / "runs/v2877_confirmation_g2_d101_dynamic_mppi"
GRID = ANCHOR / "INPUTS/drive/PUBLIC_STATIC_GRID.json"
TICKS = (2200, 2700)


def frontend():
    path = ROOT / "experiments/v2032_mppi_first_common_parallel/current_map.py"
    spec = importlib.util.spec_from_file_location("g3_qualified_mppi_frontend", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.PUBLIC = GRID
    front = module.Frontend(np, public_sha256=module.sha(GRID), parameter_sha256=module.sha(module.PARAMS))
    return module, front


def sampled_roots(first):
    yield first["origin"]["body"], first["packet"]
    scope = ANCHOR / "drive/vehicle"
    with gzip.open(scope / "SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    tick = TICKS[1]
    packet = packets[tick // 5]
    assert packet["native_tick"] == tick and packet["time"] > first["packet"]["time"]
    with np.load(scope / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        q, v = trace["qpos"][tick - 1], trace["qvel"][tick - 1]
        w, x, y, z = q[3:7]
        yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
        body = [*map(float, q[:2]), yaw, float(v[0] * math.cos(yaw) + v[1] * math.sin(yaw)), float(v[5])]
    yield body, packet


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    for file, expected in inputs.read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert inputs.digest((ROOT / file).read_bytes()) == expected, file
    drive = OUT / "drive"
    drive.mkdir()
    source = ANCHOR / "drive"
    first = inputs.read(source / "DECISION_INPUT.json")
    expected = inputs.read(source / "DECISION.json")["proposal"]
    assert inputs.read(source / "RESULT.json")["passed"]
    layout = first["public"]["known"]["layout_id"]
    registered = seed_row(layout)
    full_route = np.asarray(first["task"]["path"])
    cursor = 0
    results = []
    module, front = frontend()
    with (drive / "PEER.console").open("wb") as stream:
        session = Client(stream)
        try:
            for index, (body, packet) in enumerate(sampled_roots(first)):
                budget = DecisionBudget()
                if index == 0:
                    startup = session.start(registered, budget)
                else:
                    cursor = route_cursor(full_route, body, cursor)
                tick = packet["native_tick"]
                path = full_route[cursor:].tolist()
                reading = module.digest({"body": body, "scan": packet})
                grid = front.build({
                    "schema": "PHASE_CURRENT_SOLVER_INPUT_V1", "method": "MPPI", "run_id": "g3-saved-native-peer",
                    "native_tick": tick, "sim_time": packet["time"], "body": body, "scan": packet,
                    "steering": [], "controller_memory": {}, "goal_xy": first["task"]["goal_xy"],
                    "public_route": [row[:2] for row in path], "measurement_source_packet_sha256": reading,
                    "motion_class_prior_only": True, "physical_authority": False,
                })
                grid_sha = hashlib.sha256(bytes(grid["cells"])).hexdigest()
                result = session.solve({
                    "tick": tick, "pose": grid["rear_pose_speed"], "route": path, "cells": grid["cells"],
                    "origin": grid["origin"], "footprint": grid["footprint_xy"],
                }, budget)
                witness = {**result, "costmap_sha256": grid_sha, "measurement_sha256": reading, "cursor": cursor}
                with (drive / f"REPLY_{tick}.json").open("xb") as file:
                    file.write(inputs.encode(witness))
                assert result["status"] == 0 and result["solver_calls"] == 1
                assert result["episode_solver_calls"] == index + 1
                if index == 0:
                    assert all(witness[k] == expected[k] for k in ("command", "costmap_sha256", "measurement_sha256"))
                results.append(witness)
        finally:
            session.close()
    assert session.process.returncode == 0 and [item["tick"] for item in results] == list(TICKS)
    with (drive / "RESULT.json").open("xb") as file:
        file.write(inputs.encode({"status": "ACTUAL_G2_ENTRY_CHECK_PASSED",
            "scope": "G3_SAVED_INPUT_PERSISTENT_NATIVE_SESSION", "seed": startup["seed"], "queries": results,
            "first_reply_exact": True, "model_loads": 0, "vehicle_steps": 0, "replay_steps": 0,
            "formal_assignments": 0}))


if __name__ == "__main__":
    with ExitStack() as stack:
        for name in ("v1643_formal_parent_metadata/OWNER.lock", "v648_static_unknown/execution.lock"):
            lock = stack.enter_context((ROOT / "runs" / name).open("rb"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            main()
        except Exception as error:
            drive = OUT / "drive"
            drive.mkdir(exist_ok=True)
            with (drive / "FAILURE.json").open("xb") as stream:
                stream.write(inputs.encode({"type": type(error).__name__, "error": str(error), "formal_assignments": 0}))
            raise
