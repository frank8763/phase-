"""Use the registered coherent MPPI sampler at the first matched static root."""

from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
PRIOR_CODE = ROOT / "experiments/v2860_confirmation_g2_first_probe"
sys.path[:0] = [str(ROOT), str(PRIOR_CODE)]
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2855_confirmation_offline_runtime_adapters.mppi_seed import seed_row

GRID = ROOT / "runs/v2861_confirmation_g2_d101_rpp/INPUTS/drive/PUBLIC_STATIC_GRID.json"
SAMPLER = ROOT / "runs/v1319_mppi_coherent_sampling/libcoherent.so"


def native_query(request):
    command = [
        "/usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all",
        "--ro-bind", "/", "/", "--ro-bind", str(ROOT / "runs"), str(ROOT / "runs"),
        "--tmpfs", "/tmp", "--proc", "/proc", "--dev", "/dev", "--setenv", "HOME", "/tmp",
        "--setenv", "ROS_LOCALHOST_ONLY", "1", "--setenv", "ROS_DOMAIN_ID", "232",
        "--setenv", "LD_PRELOAD", str(SAMPLER), "--setenv", "PHASE_COHERENT_NOISE", "1",
        sys.executable, "-B", str(HERE / "native.py"),
    ]
    peer = subprocess.run(command, input=entry.inputs.encode(request), capture_output=True, timeout=35)
    if peer.returncode:
        raise RuntimeError(peer.stderr.decode(errors="replace")[-4500:])
    reply, = [line for line in peer.stdout.decode().splitlines() if line.startswith("PHASE_MPPI_RESULT ")]
    return json.loads(reply.removeprefix("PHASE_MPPI_RESULT "))


def work():
    runner, _, fixed, policy = entry.contracts()
    request = json.load(sys.stdin)
    origin, public, task, packet = (request[key] for key in ("origin", "public", "task", "packet"))
    assert set(request) == {"public", "origin", "task", "packet"}
    assert set(packet) == {"native_tick", "time", "xy", "yaw", "ranges"}
    assert set(public) == {"known", "actuator_ids", "limits", "slew_per_second", "dt"}
    assert origin["native_tick"] == packet["native_tick"] == 2200
    path = ROOT / "experiments/v2032_mppi_first_common_parallel/current_map.py"
    module = entry.load(path, "g2_d101_registered_mppi_frontend")
    module.PUBLIC = GRID
    front = module.Frontend(np, public_sha256=module.sha(GRID), parameter_sha256=module.sha(module.PARAMS))
    digest = module.digest({"body": origin["body"], "scan": packet})
    grid = front.build({
        "schema": "PHASE_CURRENT_SOLVER_INPUT_V1", "method": "MPPI", "run_id": "g2-d101-static",
        "native_tick": origin["native_tick"], "sim_time": packet["time"], "body": origin["body"], "scan": packet,
        "steering": [], "controller_memory": {}, "goal_xy": task["goal_xy"],
        "public_route": [row[:2] for row in task["path"]], "measurement_source_packet_sha256": digest,
        "motion_class_prior_only": True, "physical_authority": False,
    })
    response = native_query({
        "tick": origin["native_tick"], "pose": grid["rear_pose_speed"], "route": task["path"],
        "cells": grid["cells"], "origin": grid["origin"], "footprint": grid["footprint_xy"],
        "seed": seed_row("D101"),
    })
    response.update(costmap_sha256=sha256(bytes(grid["cells"])).hexdigest(), measurement_sha256=digest)
    result = {"proposal": response, "certificates": [], "selected": None}
    command = response.get("command")
    if response["status"] == 0 and command is not None:
        speed, yaw = command
        if .005 <= speed <= .10000001 and abs(yaw) <= speed / 1.32 + 1e-8:
            speed = min(.1, speed)
            yaw = max(-speed / 1.32, min(yaw, speed / 1.32))
            for length in entry.DURATIONS:
                commands = [[speed, yaw]] * length
                proof, poses = entry.certify(runner, fixed, policy, public, origin, np.vstack((commands, entry.STOP)))
                progress = math.dist(origin["body"][:2], task["goal_xy"]) - math.dist(poses[-1, :2], task["goal_xy"])
                result["certificates"].append({"motion_ticks": length, "progress_m": progress, "proof": proof})
                if proof["admitted"] and progress >= .005:
                    result["selected"] = {"decision_tick": origin["native_tick"],
                                          "decision_root_sha256": entry.inputs.digest(entry.inputs.encode(origin)),
                                          "motion_ticks": length, "end_tick": origin["native_tick"] + length + 2200,
                                          "proof": proof, "commands": commands}
                    break
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    if sys.argv[1:] == ["worker"]:
        work()
    else:
        entry.HERE = HERE
        entry.OUT = OUT
        entry.METHOD = "V2852-D101-static-MPPI"
        entry.main()
