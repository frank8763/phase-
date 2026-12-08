"""Run the established static capability driver with the retained RPP method."""

import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
PRIOR_CODE = ROOT / "experiments/v2860_confirmation_g2_first_probe"
sys.path[:0] = [str(ROOT), str(PRIOR_CODE)]
from experiments.v2860_confirmation_g2_first_probe import check as entry


def work():
    runner, driver, fixed, policy = entry.contracts()
    candidate = entry.bind("v2644_staggered_signed_native_entry")
    candidate.GRID = OUT / "INPUTS"
    r = json.load(sys.stdin)
    public, origin, task, packet = (r[name] for name in ("public", "origin", "task", "packet"))
    assert set(r) == {"public", "origin", "task", "packet"}
    assert set(packet) == {"native_tick", "time", "xy", "yaw", "ranges"}
    assert set(public) == {"known", "actuator_ids", "limits", "slew_per_second", "dt"}
    assert origin["native_tick"] == packet["native_tick"] == 2200
    steering = np.zeros(10)
    steering[[7, 9]] = origin["steering"]["position"]
    view = SimpleNamespace(
        body=lambda: tuple(origin["body"]), scan=lambda: packet, count=2200,
        d=SimpleNamespace(time=packet["time"], qpos=steering),
        adapter=SimpleNamespace(last=np.asarray(origin["controller_memory"]["last_ctrl"]),
                                integral=origin["controller_memory"]["integral"]),
    )
    reply = candidate.rpp(driver, view, task, {}, OUT / "drive")
    result = {"proposal": reply, "certificates": [], "selected": None}
    command = reply.get("command")
    if reply.get("status") == 0 and command is not None:
        speed, yaw = command
        if .005 <= speed <= .1 and abs(yaw) <= speed / 1.32 + 1e-12:
            for length in entry.DURATIONS:
                commands = [command] * length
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
        entry.METHOD = "V2852-D101-static-RPP"
        entry.main()
