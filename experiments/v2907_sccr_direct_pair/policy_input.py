"""Build SCCR-CP policy records from the shared measured frame and applied history."""

from copy import deepcopy

import numpy as np

from experiments.manual_four_lane.sccr_stop_transition import digest
from experiments.v2907_sccr_direct_pair.observation import bind_assembler, packet, shared_frame


class SCCRPolicyInput:
    def __init__(self, episode_id, goal_xy, body_path, *, assembler_sha256, base_actor, residual_actor):
        self.episode_id = episode_id
        self.goal_xy = goal_xy.copy()
        self.body_path = deepcopy(body_path)
        self.assemble = bind_assembler(assembler_sha256)
        self.actors = {107: base_actor, 186: residual_actor}
        self.last_tick = -1
        self._counts = {"forward_attempts": 0, "forward_returns": 0, "inflight": None}

    def counts(self):
        return deepcopy(self._counts)

    def _forward(self, dimension, features, tick, budget):
        budget.remaining()
        if features.shape != (dimension,) or features.dtype != np.float32 or not np.isfinite(features).all():
            raise ValueError("SCCR actor input has an invalid dimension or feature value")
        self._counts["forward_attempts"] += 1
        self._counts["inflight"] = {"native_tick": tick, "dimension": dimension}
        action = self.actors[dimension].predict_component(features, receipt_id=str(tick))
        self._counts["forward_returns"] += 1
        self._counts["inflight"] = None
        budget.remaining()
        value = np.asarray(action)
        if (value.shape != (2,) or value.dtype != np.float32 or not np.isfinite(value).all()
                or (abs(value) > 1.).any()):
            raise ValueError("SCCR actor returned an invalid normalized action")
        return value

    def capture(self, root, scan, blocks, cursor, previous, *, pair_sensor_qualified, budget):
        """Use the same decision budget for both frozen policy calls."""
        budget.remaining()
        tick = root["native_tick"]
        if previous["episode_id"] != self.episode_id or tick <= self.last_tick or self._counts["inflight"] is not None:
            raise ValueError("SCCR observation is repeated, from another episode or follows an incomplete forward")
        frame = shared_frame(root, scan, blocks)
        measured = {key: deepcopy(root[key]) for key in ("native_tick", "sim_time", "body")}
        public = packet(frame, self.goal_xy, self.body_path, cursor, previous,
                        pair_sensor_qualified=pair_sensor_qualified)
        self.last_tick = tick
        observation, parts = self.assemble(np, public, lambda features: self._forward(107, features, tick, budget))
        residual = self._forward(186, observation, tick, budget)
        return {
            "sensor_packet": public,
            "sensor_packet_sha256": digest(public),
            "receipt": {"packet": measured, "scan": frame["scan"]},
            "assembly": parts,
            "observation186": observation.tolist(),
            "residual_action": residual.tolist(),
            "model_counts": self.counts(),
        }
