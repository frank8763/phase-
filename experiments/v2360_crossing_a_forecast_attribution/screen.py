"""Contrast actual actor geometry with two causal tubes on fixed A actions."""
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2360_crossing_a_forecast_attribution"
spec = importlib.util.spec_from_file_location("phase_v2360_fixed_actions",
    ROOT / "experiments/v2359_crossing_a_parked_retry_screen/screen.py")
fixed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixed)
screen = fixed.screen
ref = fixed.ref
original = screen.evaluate
original_predict = screen.predict
rollouts = {}


class PeriodicMemory(ref.GATES["RP-CCR-AXIS"]):
    def __init__(self, setup):
        super().__init__(setup)
        self.history = []

    def observe(self, scan):
        super().observe(scan)
        if scan["native_tick"] % 250 == 0 and self.estimate is not None:
            cells = np.asarray(self.estimate["outer_state_cells"])
            self.history.append((scan["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))


def capture(setup, origin, pulse):
    states, ctrl, legal = original_predict(setup, origin, pulse)
    rollouts[pulse] = states
    return states, ctrl, legal


def evaluate(gate, origin, unused_history, tick, time, actor):
    rollouts.clear()
    row = original(gate, origin, gate.history, tick, time, actor)
    setup = ref.read(fixed.REF / "vehicle/SETUP.json")
    radius = setup["actor"]["radius_m"]
    task = ref.read(fixed.REF.parents[2] / "TASKS.json")["tasks"]["visible_crossing_A"]
    goal = np.asarray(task["goal_xy"])
    for item in row["checks"]:
        states = rollouts[item["pulse_native"]]
        target = actor[tick-1:tick-1+len(states)]
        offset = target-states[:, :2]
        c, s = np.cos(states[:, 2]), np.sin(states[:, 2])
        local = np.column_stack((offset[:, 0]*c+offset[:, 1]*s, -offset[:, 0]*s+offset[:, 1]*c))
        separation = abs(local)-np.array([.44, .375])
        dynamic_m = np.linalg.norm(np.maximum(separation, 0), axis=1)+np.minimum(separation.max(axis=1), 0)-radius
        item["offline_actual_actor_minimum_m"] = float(dynamic_m.min()-.002)
        item["offline_actual_actor_minimum_native"] = tick+int(dynamic_m.argmin())
        item["prediction_terminal_distance_m"] = float(np.linalg.norm(states[-1, :2]-goal))
    return row


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {2}
    for path, expected in ref.read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == expected, path
    ref.GATES["RP-CCR-AXIS"] = PeriodicMemory
    screen.evaluate, screen.predict = evaluate, capture
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = fixed.evaluate()
    prior = ref.read(ROOT / "runs/v2359_crossing_a_parked_retry_screen/drive/RESULT.json")
    for a, b in zip(result["checks"], prior["checks"], strict=True):
        assert a["native_tick"] == b["native_tick"]
        for x, y in zip(a["checks"], b["checks"], strict=True):
            assert x["rollout_state_sha256"] == y["rollout_state_sha256"]
            assert x["rollout_ctrl_sha256"] == y["rollout_ctrl_sha256"]
            assert x["forecast_variants"]["bounded_speed_acceleration"] == y["forecast_variants"]["bounded_speed_acceleration"]
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
