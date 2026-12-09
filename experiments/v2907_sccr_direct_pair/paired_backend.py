"""Bind the timed paired episode to the common plant and SCCR command memory."""

import numpy as np

from experiments.v2176_sccr_common_plant_component.assemble import builders
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget
from experiments.v2884_confirmation_g3_episode_contract.drive import Proposal
from experiments.v2897_confirmation_g3_d101_dynamic_first.check import MeasuredBackend
from experiments.v2907_sccr_direct_pair.decision_worker import exchange


class PairedBackend(MeasuredBackend):
    def __init__(self, vehicle, public, fixed, task, method, out, manifest, emit, *,
                 sensors, save_frame, policy=None, memory=None, actor_peer=None):
        super().__init__(vehicle, public, fixed, task, method, out, manifest, emit)
        self.sensors, self.save_frame = sensors, save_frame
        self.policy, self.memory, self.actor_peer = policy, memory, actor_peer
        self.frame = self.pending = None
        self.shared_sensor_failure = None
        if self.method == "SCCR-CP":
            if any(component is None for component in (policy, memory, actor_peer)):
                raise ValueError("SCCR-CP requires the frozen policy and applied command history")
            self.waypoint = builders(np)["room"]()
            self.waypoint.path_world = np.asarray(policy.body_path, dtype=np.float32)
            self.waypoint.goal_xy = np.asarray(policy.goal_xy, dtype=np.float32)
            self.waypoint.wp_index = 0

    @property
    def native_tick(self):
        return self.vehicle.count

    def _body(self):
        return {"native_tick": self.native_tick, "sim_time": float(self.vehicle.d.time),
                "body": list(self.vehicle.body()), "velocity": self.vehicle.d.qvel[:2].tolist()}

    def _capture(self, root, scan, budget):
        if self.frame is None or self.frame["native"] != root["native_tick"]:
            frame, raw, profile = self.sensors.capture(root, scan, budget)
            self.save_frame(frame, raw, profile)
            self.frame = frame

    def _note_sensor_failure(self, error):
        if self.shared_sensor_failure is None:
            self.shared_sensor_failure = {"native_tick": self.native_tick, "error": str(error)}
            self.emit({"kind": "common_sensor_failure", **self.shared_sensor_failure})

    def measure(self, budget):
        if self.shared_sensor_failure is not None:
            raise ValueError("The arm lacks complete common sensor evidence")
        try:
            root = super().measure()
            self._capture(root, self.vehicle.sensor_rows[-1], budget)
        except (ValueError, OSError, RuntimeError, AssertionError) as error:
            self._note_sensor_failure(error)
            raise ValueError(f"Common sensor acquisition failed: {error}") from error
        return root

    def prefix_proof(self, root, count, budget):
        return self.motion_worker(root, "prefix", budget, count=count)["proof"]

    def _exchange(self, operation, root, budget, **fields):
        return exchange(operation, self.method, root, self.public, self.vehicle.sensor_rows, self.dynamic,
                        budget, **fields)

    def propose(self, root, route, cursor, budget):
        if self.method == "RP-CCR":
            result = self._exchange("rp_proposal", root, budget, route=route)
            self.emit({"kind": "native_proposal", "tick": root["native_tick"], "result": result})
            return {"origin_sha256": result["origin_sha256"], "reply": result["proposal"]}
        if self.frame is None or self.frame["native"] != root["native_tick"] or self.pending is not None:
            raise ValueError("SCCR-CP proposal lacks a fresh frame and settled command history")
        self.waypoint.robot_xy = np.asarray(root["body"][:2], dtype=np.float32)
        self.waypoint._update_waypoint()
        with self.actor_peer.decision(budget):
            record = self.policy.capture(root, self.frame["scan"], self.frame["blocks"], self.waypoint.wp_index,
                                         self.memory.previous_action(), pair_sensor_qualified=True, budget=budget)
        proposal = self.memory.propose(record)
        self.pending = root, proposal
        self.emit({"kind": "sccr_proposal", "tick": root["native_tick"], "record": record,
                   "common_rear_cursor": cursor, "sccr_body_waypoint": self.waypoint.wp_index,
                   "proposal": proposal})
        return proposal

    def certify(self, root, route, proposal, remaining, budget):
        if self.method == "RP-CCR":
            result = self._exchange("rp_certificate", root, budget, route=route, proposal=proposal, remaining=remaining)
        else:
            if self.pending is None or self.pending[1]["token"] != proposal["token"]:
                raise ValueError("SCCR-CP candidate does not bind the pending policy proposal")
            result = self._exchange("sccr_certificate", root, budget, command=proposal["request"], remaining=remaining)
        self.emit({"kind": "worker_result", "mode": "candidate", "tick": root["native_tick"], "result": result})
        return Proposal(result["reason"], result["solver_calls"], tuple(result["certificate_durations"]),
                        result["commands"], result["proof"])

    def reject_pending(self):
        if self.pending is not None:
            _, proposal = self.pending
            self.memory.reject(self._body(), proposal["token"], self.vehicle.commands)
            self.pending = None

    def advance(self, commands, *, segment, on_send=None, on_applied=None):
        start = self._body()
        if self.memory is not None and segment == "motion":
            if self.pending is None or len(commands) != 5:
                raise ValueError("SCCR-CP applied motion requires the pending five-step command")
            _, proposal = self.pending
            if not all(list(row) == proposal["request"][:2] for row in commands):
                raise ValueError("Admitted body commands differ from the SCCR projection")

        for offset, (speed, yaw) in enumerate(commands):
            if self.native_tick % 5 == 0 and (self.frame is None or self.frame["native"] != self.native_tick):
                try:
                    scan = self.vehicle.scan()
                    if self.shared_sensor_failure is None:
                        self._capture(self._body(), scan, DecisionBudget())
                except (ValueError, OSError, RuntimeError, AssertionError) as error:
                    if segment != "complete_stop":
                        raise
                    self._note_sensor_failure(error)
            if offset == 0 and on_send is not None:
                on_send()
            self.vehicle.step(float(speed), float(yaw), False)
            if offset == 0 and on_applied is not None:
                on_applied(self.native_tick, self.vehicle.commands)

        if self.memory is not None:
            end = self._body()
            if segment == "motion":
                receipt = self.memory.commit_motion(end, proposal["token"], self.vehicle.commands)
                self.pending = None
            else:
                receipt = self.memory.advance_stationary(segment, start, end, self.vehicle.commands,
                                                        authorized_advance=True)
            self.emit({"kind": "sccr_applied_memory", "segment": segment, "tick": end["native_tick"],
                       "receipt": receipt})
