"""Recompute the frozen RP-CCR analytical profile and compare its recorded yaw."""
import fcntl
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2322_static_paired_validation"
sys.path.insert(0, str(ROOT / "experiments/v1067_causal_replan_brake_reserve"))
from kernel import predict, public_setup


def read(path):
    return json.loads(path.read_text())


def main():
    assert os.sched_getaffinity(0) == {2} and Path(os.environ["PHASE_REPO"]) == ROOT
    key = "southwest_gentle_turn"
    task = read(OUT / "TASKS.json")["tasks"][key]
    drive = OUT / key / "RP-CCR/drive"
    profile = read(drive / "profile/RPCCR_LIVE_PROFILE_PROOF.json")
    result = read(drive / "RESULT.json")
    assert result["termination"] == "RPCCR_PROFILE_CADENCE_OR_END"
    assert profile["allow_replan"] is False and profile["functional_goal_source"]
    first = read(drive / "profile/RPCCR_LIVE_INPUTS.json")[0]
    assert first["native_tick"] == 0
    first.update(sim_time=0.0, body_measured_at=0.0, sent_at=0.0, dynamic_discovered=False)
    setup = public_setup(read(drive / "vehicle/SETUP.json"))
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        states, _, planned, _ = predict(setup, first, profile["actions"], tail=False)
    normal = result["normal_native"]
    assert len(planned) == normal == profile["analytical_native"]
    with np.load(drive / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        pose = trace["qpos"]
    w, x, y, z = pose[:, 3:7].T
    measured_yaw = np.r_[task["start_yaw"], np.arctan2(2*(w*z+x*y), 1-2*(y*y+z*z))]
    action_boundaries = np.cumsum([0, *(row["ticks"] for row in profile["actions"])])
    yaw_error = abs(math.remainder(states[-1, 2] - task["goal_yaw"], math.tau))
    assert yaw_error <= 0.15 and result["heading_error_rad"] > 0.15
    report = {
        "task": key, "method": "RP-CCR", "new_physical_steps": 0, "solver_searches": 0,
        "goal_yaw_rad": task["goal_yaw"], "predicted_terminal_yaw_error_rad": yaw_error,
        "actual_settled_yaw_error_rad": result["heading_error_rad"],
        "frozen_profile_analytical_ticks": len(planned), "replanning_enabled": profile["allow_replan"],
        "matched_yaw_by_action_boundary": [
            {"native_tick": int(i), "predicted_yaw_rad": float(states[i, 2]),
             "measured_yaw_rad": float(measured_yaw[i])} for i in action_boundaries
        ],
    }
    with (OUT / "RPCCR_SAVED_PROFILE_DIAGNOSIS.json").open("x") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
