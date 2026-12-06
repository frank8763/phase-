"""Independently reconstruct the ablated run and compare exact paired prefixes."""
import gzip
import json
from pathlib import Path
import sys

import numpy as np

from ablation import mover
from dispatch import EXP,LIVE,OUT,RECOVERY,load


def main(output,key):
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    recovery=load(EXP/"v2533_heldout_dynamic_reference_audit_recovery/run.py","phase_v2545_independent_causal_reader")
    recovery.LIVE=OUT
    recovery.modules=mover.modules
    recovery.execute=mover.execute
    recovery.audit(output,key)
    baseline=LIVE/key/"drive"
    sensor=[]
    for path in (baseline,output):
        with gzip.open(path/"vehicle/SENSORS.json.gz","rt") as stream:
            sensor.append(json.load(stream))
    scan_diff=next((a["native_tick"] for a,b in zip(*sensor) if a!=b),None)
    commands=[base.read(path/"vehicle/BODY_COMMANDS.json") for path in (baseline,output)]
    command_diff=next((row for row,(a,b) in enumerate(zip(*commands))
                       if a[1:3]!=b[1:3] or a[5]!=b[5]),None)
    state_matches=None
    with np.load(baseline/"vehicle/NATIVE_TRACE.npz",allow_pickle=False) as a,np.load(
        output/"vehicle/NATIVE_TRACE.npz",allow_pickle=False,
    ) as b:
        count=min(len(a["qpos"]),len(b["qpos"]))
        matches=np.ones(count,dtype=bool)
        for name in ("qpos","qvel","ctrl","mocap_pos","mocap_quat","time"):
            same=a[name][:count]==b[name][:count]
            matches &= same.reshape(count,-1).all(axis=1)
        unequal=np.flatnonzero(~matches)
        state_matches=int(unequal[0]) if len(unequal) else count
    assert state_matches>=mover.DEPARTURE
    assert scan_diff is None or scan_diff>mover.DEPARTURE
    assert command_diff is None or command_diff>=mover.DEPARTURE
    old=base.read(RECOVERY/key/"drive/RESULT.json")
    new=base.read(output/"TRAJECTORY_AUDIT.json")
    assert old["passed"] and new["passed"]
    result={"matched_native_states":state_matches,"first_command_difference_native":command_diff,
            "first_scan_difference_native":scan_diff,"axis_memory":old["observation"],
            "axis_ablation":new["observation"],"axis_memory_goal_distance_m":old["terminal_goal_distance_m"],
            "axis_ablation_goal_distance_m":new["terminal_goal_distance_m"],
            "axis_memory_actual_steps":old["physical_steps"],"axis_ablation_actual_steps":new["physical_steps"],
            "original_audit_censor_preserved":True}
    (output/"MATCHED_AXIS_PAIR.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main(Path(sys.argv[1]),sys.argv[2])
