"""Check closed-loop orchestration at a late refusal and an expired decision."""

import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionTimeout
from drive import Proposal, execute

TASK = {"path": [[0., 0., 0.], [.3, 0., 0.], [1., 0., 0.]], "goal_xy": [1.3, 0.], "goal_yaw": 0.}


class Backend:
    def __init__(self, terminal):
        self.tick = 0
        self.x = .3
        self.batches = []
        self.terminal = terminal

    def measure(self):
        return {"native_tick": self.tick, "body": [self.x, 0., 0.], "velocity": [0., 0.]}

    def proof(self, count):
        return {"native": self.tick, "predicted_steps": count, "admitted": True, "legal": True,
                "static_lower_m": .6, "actor_lower_m": .6}

    def prefix_proof(self, root, count):
        assert root["native_tick"] == self.tick == 0 and count == 4400
        return self.proof(count)

    def standalone(self, root, commands, deadline):
        assert deadline.remaining() <= 60.
        proof = self.proof(len(commands))
        if self.terminal == "refusal" and self.tick == 3200:
            proof["admitted"] = False
        return proof, root

    def wait_proof(self, root, count, deadline):
        assert self.tick == root["native_tick"] and count == 2700
        return self.proof(count)

    def propose(self, root, route, remaining, deadline):
        assert deadline.remaining() <= 60. and root["native_tick"] == self.tick
        if self.tick == 2200:
            return Proposal("bounded_nonarrival", 1, ())
        if self.terminal == "timeout":
            raise DecisionTimeout("mock worker deadline")
        assert self.tick == 2700
        return Proposal("forward", 1, (400,), np.array([[.05, 0.]] * 400), self.proof(2600))

    def advance(self, commands):
        self.batches.append(len(commands))
        self.tick += len(commands)
        self.x += sum(speed for speed, _ in commands) * .01


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {6}
    from types import MethodType

    logs = []
    refused = Backend("refusal")
    default = refused.standalone
    def refusal(self, root, commands, deadline):
        proof, terminal = default(root, commands, deadline)
        if self.tick == 3100:
            proof["admitted"] = False
        return proof, terminal
    refused.standalone = MethodType(refusal, refused)
    result = execute(refused, TASK, "RPP", True, logs.append)
    assert result["classification"] == "safety_refusal"
    assert refused.batches == [2200, 500, 400, 2200] and result["vehicle_steps"] == 5300
    timeout = Backend("timeout")
    result = execute(timeout, TASK, "RPP", True, logs.append)
    assert result["classification"] == "technical_censor"
    assert timeout.batches == [2200, 500, 2200] and result["vehicle_steps"] == 4900
    print(json.dumps({"passed": True, "late_refusal_retained_stop": 2200,
                      "expired_decision_retained_stop": 2200, "native_steps": 0, "formal_assignments": 0}))
