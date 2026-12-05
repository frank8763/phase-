"""V2281 live RP-CCR output adapter.

The adapter consumes one fresh measured packet per request and turns a
bounded RP-CCR analytical request profile into the declared vehicle command
domain.  It does not read saved trajectories or restore historical state.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np


class LiveRPCCR:
    def __init__(self, root: Path, task: dict, vehicle, output: Path):
        self.root = Path(root)
        self.task = task
        self.vehicle = vehicle
        self.output = Path(output)
        self.setup = json.loads((self.vehicle.out / "SETUP.json").read_text())
        self.actions = None
        self.action_index = 0
        self.action_remaining = 0
        self.last_tick = -1
        self.input_rows = []
        self.source = None
        self.replan_count = 0
        self.allow_replan = os.environ.get("V2281_RPCCR_ALLOW_REPLAN", "0") == "1"
        self.max_replans = int(os.environ.get("V2281_RPCCR_MAX_REPLANS", "0"))

    @staticmethod
    def _packet(vehicle, packet: dict) -> dict:
        # V2281's verified model uses qpos addresses 7/9 and qvel addresses
        # 6/8 for the two front steering joints.  Read them from the live
        # MuJoCo state on every request.
        steering = np.asarray(
            [vehicle.d.qpos[7], vehicle.d.qpos[9], vehicle.d.qvel[6], vehicle.d.qvel[8]],
            dtype=float,
        )
        return {
            "body": list(packet["body"]),
            "native_tick": int(packet["native_tick"]),
            "sim_time": float(packet["sim_time"]),
            "body_measured_at": float(packet["sim_time"]),
            "sent_at": float(packet["sim_time"]),
            "dynamic_discovered": False,
            "steering": {
                "position": steering[:2].tolist(),
                "velocity": steering[2:].tolist(),
                "native_tick": int(packet["native_tick"]),
                "measured_at": float(packet["sim_time"]),
            },
            "controller_memory": {
                "last_ctrl": np.asarray(vehicle.adapter.last, dtype=float).tolist(),
                "integral": float(vehicle.adapter.integral),
            },
        }

    def _start_profile(self, packet: dict) -> None:
        import sys

        planner_root = self.root / "experiments/v2281_strong_common_comparison"
        if str(planner_root) not in sys.path:
            sys.path.insert(0, str(planner_root))
        from rpccr_planner import construct

        # The default search remains the registered bounded budget.  A retry
        # may request a larger finite diagnostic budget explicitly through the
        # environment, while preserving the same planner, geometry and
        # safety checks.  This is useful for separating a search-cap entry
        # failure from an output-mapping failure without silently changing a
        # formal task's source.
        wall_s = float(os.environ.get("V2281_RPCCR_SEARCH_WALL_S", "20.0"))
        max_expansions = int(os.environ.get("V2281_RPCCR_SEARCH_MAX_EXPANSIONS", "100000"))
        proposal = construct(
            self.setup,
            packet,
            None,
            self.task["goal_xy"],
            wall_s=wall_s,
            max_expansions=max_expansions,
        )
        if not proposal.get("passed"):
            self.output.mkdir(parents=True, exist_ok=True)
            (self.output / "RPCCR_LIVE_PROFILE_REJECTION.json").write_text(
                json.dumps(proposal, indent=2) + "\n"
            )
            raise RuntimeError("RPCCR_LIVE_PROFILE_REJECTED:" + str(proposal.get("status")))
        self.actions = list(proposal["actions"])
        self.action_index = 0
        self.action_remaining = int(self.actions[0]["ticks"]) if self.actions else 0
        self.replan_count += 1
        self.output.mkdir(parents=True, exist_ok=True)
        proof = {
                    "replan_index": self.replan_count,
                    "allow_replan": self.allow_replan,
                    "max_replans": self.max_replans,
                    "status": "FINITE_PROGRESS_SOURCE_NOT_ARRIVAL",
                    "functional_goal_source": bool(proposal.get("functional_goal_source")),
                    "minimum_raw_m": proposal.get("minimum_raw_m"),
                    "checks": proposal.get("checks"),
                    "actions": self.actions,
                    "analytical_native": proposal.get("analytical_native"),
                    "search_budget": {
                        "wall_s": wall_s,
                        "max_expansions": max_expansions,
                    },
                    "source_kind": "fresh_measured_packet_and_public_map",
                    "historical_trace_read": False,
                }
        (self.output / f"RPCCR_LIVE_PROFILE_PROOF_{self.replan_count:02d}.json").write_text(
            json.dumps(proof, indent=2) + "\n"
        )
        (self.output / "RPCCR_LIVE_PROFILE_PROOF.json").write_text(
            json.dumps(
                proof,
                indent=2,
            )
            + "\n"
        )

    def solve(self, packet: dict) -> dict:
        tick = int(packet["native_tick"])
        if tick <= self.last_tick:
            raise RuntimeError("RPCCR_LIVE_TICK_NOT_MONOTONIC")
        full = self._packet(self.vehicle, packet)
        scan_sha = hashlib.sha256(
            json.dumps(packet["scan"], sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        self.input_rows.append(
            {
                "native_tick": tick,
                "body": full["body"],
                "steering": full["steering"],
                "controller_memory": full["controller_memory"],
                "scan_sha256": scan_sha,
            }
        )
        if self.actions is None:
            self._start_profile(full)
        elif (
            self.allow_replan
            and self.action_index >= len(self.actions) - 1
            and self.action_remaining <= 0
            and self.replan_count < self.max_replans
        ):
            self._start_profile(full)
        while self.action_remaining <= 0 and self.action_index + 1 < len(self.actions):
            self.action_index += 1
            self.action_remaining = int(self.actions[self.action_index]["ticks"])
        if not self.actions or self.action_index >= len(self.actions):
            raise RuntimeError("RPCCR_LIVE_PROFILE_EXHAUSTED")
        action = self.actions[self.action_index]
        speed = float(action.get("speed", 0.0)) if action["kind"] == "move" else 0.0
        target = float(action.get("target", 0.0)) if action["kind"] == "move" else 0.0
        command = [speed, speed * np.tan(target) / 0.6]
        self.action_remaining -= 1
        self.last_tick = tick
        return {
            "status": "SOLVER_REPLY",
            "command": command,
            "solver_calls": 1,
            "profile_index": self.action_index,
            "profile_remaining": self.action_remaining,
            "live_sensor_packet_bound": True,
            "scan_sha256": scan_sha,
        }

    def close(self) -> None:
        if self.output:
            (self.output / "RPCCR_LIVE_INPUT_BINDING.json").write_text(
                json.dumps(
                    {
                        "live_packets": len(self.input_rows),
                        "native_ticks": [row["native_tick"] for row in self.input_rows],
                        "historical_trace_read": False,
                        "sensor_receipt_bound": True,
                    },
                    indent=2,
                )
                + "\n"
            )
            (self.output / "RPCCR_LIVE_INPUTS.json").write_text(
                json.dumps(self.input_rows, indent=2) + "\n"
            )
