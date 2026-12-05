"""Recover immutable stored evidence or audit the newly used matched arm."""
import argparse
import fcntl
import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2335_dynamic_axis_audit_recovery"
SAVED = ROOT / "runs/v2331_dynamic_axis_ablation/visible_crossing_B/AXIS-ABLATION/drive"
sys.path[:0] = [str(ROOT / "experiments" / name) for name in (
    "v2317_crossing_reacquire", "v2315_adaptive_crossing", "v2331_dynamic_axis_ablation")]
from adaptive import load
from gates import GATES

original = load("v2335_actual_dynamic_audit", ROOT / "experiments/v2317_crossing_reacquire/audit.py")


def read(path):
    return json.loads(path.read_text())


def packet(path):
    with gzip.open(path / "vehicle/SENSORS.json.gz", "rt") as stream:
        return json.load(stream)[0]


def audit(scope, output):
    name = scope.parent.name
    original.AdaptiveGate = GATES[name]
    result = original.audit(scope)
    initial = ROOT / "runs/v2299_visible_crossing_reference/visible_crossing_B/REFERENCE/drive"
    assert packet(scope) == packet(initial)
    result["first_sensor_exact"] = True
    result["method_variant"] = name
    result["persistent_axis_interval"] = name == "RP-CCR-AXIS"
    with output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    assert result["passed"]
    return result


def recover():
    original_failure = read(SAVED / "FAILURE.json")
    replay = read(SAVED / "REPLAY.json")
    assert original_failure["actual_native"] == 5490 and replay["passed"] and replay["replay_native"] == 5490
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        proof = audit(SAVED, OUT / "AXIS-ABLATION_CAUSAL_AUDIT.json")
    task = read(ROOT / "runs/v2299_visible_crossing_reference/TASKS.json")["tasks"]["visible_crossing_B"]
    with np.load(SAVED / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as data:
        q = data["qpos"][-1]
        yaw = math.atan2(2*(q[3]*q[6]+q[4]*q[5]), 1-2*(q[5]**2+q[6]**2))
        speed = float(np.linalg.norm(data["qvel"][-1, :2]))
        distance = math.dist(q[:2], task["goal_xy"])
        heading = abs(math.remainder(yaw-task["goal_yaw"], 2*math.pi))
        assert len(data["qpos"]) == 5490
    with (OUT / "AXIS-ABLATION_RECOVERED_OUTCOME.json").open("x") as stream:
        json.dump({"passed": proof["passed"], "original_failure_preserved": True,
                   "new_physical_steps": 0, "normal_native": 3290, "stop_native": 2200,
                   "goal_distance_m": distance, "heading_error_rad": heading, "final_speed_m_s": speed,
                   "development_pose_arrival": distance <= .45 and heading <= .15 and speed <= .03,
                   "minimum_actual_clearance_m": read(SAVED / "CAPABILITY_SUMMARY.json")["minimum_clearance_m"]},
                  stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["--recover"]:
        recover()
    else:
        assert len(sys.argv) == 2
        path = Path(sys.argv[1])
        audit(path, path / "TRAJECTORY_AUDIT.json")
