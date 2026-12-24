"""Bind the shared G3 episode to the qualified live plant and public workers."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe"),
                str(ROOT / "experiments/v2883_confirmation_g3_mppi_session")]
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2884_confirmation_g3_episode_contract.drive import Proposal
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget, DecisionTimeout
from experiments.v2855_confirmation_offline_runtime_adapters.mppi_seed import seed_row
from client import Client


class LiveBackend:
    def __init__(self, vehicle, public, fixed, task, method, out, manifest, emit):
        self.vehicle, self.public, self.fixed = vehicle, public, fixed
        self.task, self.method, self.out, self.manifest = task, method, out, manifest
        self.emit = emit
        self.session, self.mppi_log = None, None
        self.dynamic = vehicle.actor is not None
        if method in ("RPP", "MPPI"):
            (out / "drive/PUBLIC_SOLVER").mkdir(exist_ok=True)
        if method == "MPPI":
            grid = out / "INPUTS/drive/PUBLIC_STATIC_GRID.json"
            file = ROOT / "experiments/v2032_mppi_first_common_parallel/current_map.py"
            module = entry.load(file, "g3_registered_mppi_frontend")
            module.PUBLIC = grid
            self.frontend = module.Frontend(np, public_sha256=module.sha(grid),
                                            parameter_sha256=module.sha(module.PARAMS))
            self.frontend_digest = module.digest
            self.mppi_log = (out / "drive/PUBLIC_SOLVER/MPPI.console").open("wb")

    def __enter__(self):
        return self

    def __exit__(self, exception, value, traceback):
        try:
            if self.session is not None:
                self.session.close(terminate=exception is not None)
        finally:
            if self.mppi_log is not None:
                self.mppi_log.close()

    def measure(self):
        packet = self.vehicle.scan()
        origin = self.fixed.live_origin(self.vehicle, packet["time"])
        self.emit({"kind": "measured_root", "origin": origin, "packet": packet})
        return origin

    def advance(self, commands):
        entry.advance(self.vehicle, commands)

    def motion_worker(self, origin, mode, budget, **args):
        request = {"mode": mode, "public": self.public, "origin": origin,
                   "history": self.vehicle.sensor_rows, "method": self.method, "dynamic": self.dynamic,
                   "wall_seconds": budget.remaining(), **args}
        try:
            raw = budget.worker([sys.executable, "-B", str(HERE / "worker.py")], data=entry.inputs.encode(request))
            result = json.loads(raw)
        except subprocess.CalledProcessError as error:
            detail = error.stderr.decode(errors="replace")[-5000:]
            raise ValueError(f"Decision worker failed: {detail}") from error
        self.emit({"kind": "worker_result", "mode": mode, "tick": origin["native_tick"], "result": result})
        return result

    def prefix_proof(self, root, count):
        return self.motion_worker(root, "prefix", DecisionBudget(), count=count)["proof"]

    def standalone(self, root, commands, budget):
        value = self.motion_worker(root, "hold", budget, count=len(commands))
        measured = [0., 0.] if value["proof"]["stopped"] else [float("inf"), 0.]
        return value["proof"], {"body": value["terminal_body"], "velocity": measured}

    def wait_proof(self, root, count, budget):
        return self.motion_worker(root, "wait", budget, count=count)["proof"]

    def mppi_reply(self, root, route, budget):
        if self.session is None:
            self.session = Client(self.mppi_log)
            self.session.start(seed_row(self.task["layout_id"]), budget)
        packet = self.vehicle.sensor_rows[-1]
        digest = self.frontend_digest({"body": root["body"], "scan": packet})
        grid = self.frontend.build({
            "schema": "PHASE_CURRENT_SOLVER_INPUT_V1", "method": "MPPI", "run_id": self.out.name,
            "native_tick": root["native_tick"], "sim_time": packet["time"], "body": root["body"], "scan": packet,
            "steering": [], "controller_memory": {}, "goal_xy": route["goal_xy"],
            "public_route": [row[:2] for row in route["path"]], "measurement_source_packet_sha256": digest,
            "motion_class_prior_only": True, "physical_authority": False,
        })
        result = self.session.solve({
            "tick": root["native_tick"], "pose": grid["rear_pose_speed"], "route": route["path"],
            "cells": grid["cells"], "origin": grid["origin"], "footprint": grid["footprint_xy"],
        }, budget)
        return {**result, "costmap_sha256": hashlib.sha256(bytes(grid["cells"])).hexdigest(),
                "measurement_sha256": digest}

    def propose(self, root, route, remaining, budget):
        try:
            reply = self.mppi_reply(root, route, budget) if self.method == "MPPI" else None
        except (RuntimeError, subprocess.SubprocessError) as error:
            raise ValueError(f"Persistent native peer failed: {error}") from error
        result = self.motion_worker(root, "candidate", budget, route=route, remaining=remaining, reply=reply,
                                    source=self.manifest, out=str(self.out))
        return Proposal(result["reason"], result["solver_calls"], tuple(result["certificate_durations"]),
                        result["commands"], result["proof"])
