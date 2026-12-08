"""Qualify the registered forward DWA method on the same D101 prefix."""

import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe")]
from experiments.v2855_confirmation_offline_runtime_adapters.dwa import forward_query
from experiments.v2860_confirmation_g2_first_probe import check as entry


def work():
    runner, _, fixed, policy = entry.contracts()
    candidate = entry.bind("v2644_staggered_signed_native_entry")
    reference = entry.load(ROOT / "experiments/v1676_dwa_bounded_proposal/reference.py", "g2_frozen_dwa")
    request = json.load(sys.stdin)
    assert set(request) == {"public", "origin", "task", "packet"}
    public, origin, task, packet = (request[key] for key in ("public", "origin", "task", "packet"))
    assert set(public) == {"known", "actuator_ids", "limits", "slew_per_second", "dt"}
    assert set(packet) == {"native_tick", "time", "xy", "yaw", "ranges"}
    assert origin["native_tick"] == packet["native_tick"] == 2200
    view = SimpleNamespace(body=lambda: origin["body"], scan=lambda: packet)
    manifest = entry.inputs.read(OUT / "SOURCE_READBACK.json")["files"]
    config = ROOT / entry.inputs.DWA_CONFIG
    reply = forward_query(candidate, reference, config, manifest[entry.inputs.DWA_CONFIG],
                          manifest, view, {"leg": task["path"]})
    result = {"proposal": reply, "certificates": [], "selected": None}
    speed, yaw = reply["command"]
    if reply["status"] == 0 and .005 <= speed <= .1 and abs(yaw) <= speed / 1.32 + 1e-12:
        for length in entry.DURATIONS:
            commands = [reply["command"]] * length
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
        entry.METHOD = "V2852-D101-static-DWA"
        entry.main()
