"""Check candidate ordering, full brake and technical disposition with stubs."""

import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget
from select_candidate import choose

ROOT_STATE = {"body": [0., 0., 0.]}
GOAL = [5., 0.]


def main():
    assert os.sched_getaffinity(0) == {6}
    observed = []

    def simulate(commands, budget):
        motion = len(commands) - 2200
        assert budget.remaining() <= 60. and np.all(commands[-2200:] == 0.)
        return {"admitted": motion <= 800}, [motion * .001, 0., 0.]

    def select(method, reply, remaining=24000, check=simulate):
        return choose(method, reply, ROOT_STATE, GOAL, remaining, check, DecisionBudget(), observed.append)

    raw = {"status": 0, "command": [.08, 0.]}
    result = select("RPP", raw)
    assert result.reason == "forward" and result.certificate_durations == (2100, 1600, 800)
    assert len(result.commands) == 800
    result = select("DWA", raw, remaining=600)
    assert result.certificate_durations == (400,) and len(result.commands) == 400

    def obstructed(commands, budget):
        proof, pose = simulate(commands, budget)
        return {**proof, "admitted": False}, pose

    assert select("RPP", raw, check=obstructed).reason == "safety_refusal"
    assert select("DWA", {"status": 0, "command": [-.02, 0.]}).reason == "bounded_nonarrival"
    assert select("RP-CCR", {"code": 5, "actions": []}).reason == "technical_censor"
    profile = {"code": 0, "actions": [[2, 1600, 0], [5, 1000, 0], [2, 800, 0]]}
    assert select("RP-CCR-AXIS", profile).certificate_durations == (1600, 800)
    mppi = select("MPPI", {"status": 0, "command": [.100000006, .1 / 1.32 + 2e-9]})
    assert len(mppi.commands) == 800 and np.all(mppi.commands[:, 0] == .1)
    assert np.all(mppi.commands[:, 1] == .1 / 1.32)
    print(json.dumps({"passed": True, "cases": 7, "new_model_loads": 0, "formal_assignments": 0}))


if __name__ == "__main__":
    main()
