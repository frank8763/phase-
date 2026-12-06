"""Reconstruct the vertical ablation and report its paired physical readout."""
import gzip
import json
from pathlib import Path
import sys

import numpy as np

from ablation import mover
from dispatch import EXP,REFERENCE,load


def main(output,key):
    helper=load(EXP/"v2551_vertical_common_full_stop_departure/audit.py","phase_v2553_reused_vertical_audit")
    helper.reference=mover
    helper.audit(output,key)
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    original=REFERENCE/key/"drive"
    a,b=[base.read(path/"vehicle/BODY_COMMANDS.json") for path in (original,output)]
    first_command=next((i for i,(left,right) in enumerate(zip(a,b))
                       if left[1:3]!=right[1:3] or left[5]!=right[5]),None)
    with gzip.open(original/"vehicle/SENSORS.json.gz","rt") as stream:
        expected=json.load(stream)
    with gzip.open(output/"vehicle/SENSORS.json.gz","rt") as stream:
        actual=json.load(stream)
    first_packet=next((a["native_tick"] for a,b in zip(expected,actual) if a!=b),None)
    with np.load(original/"vehicle/NATIVE_TRACE.npz",allow_pickle=False) as a, np.load(
        output/"vehicle/NATIVE_TRACE.npz",allow_pickle=False,
    ) as b:
        count=min(len(a["qpos"]),len(b["qpos"]))
        mask=np.ones(count,dtype=bool)
        for name in ("qpos","qvel","ctrl","mocap_pos","mocap_quat","time"):
            match=(a[name][:count]==b[name][:count]).reshape(count,-1).all(axis=1)
            mask &= match
        divergent=np.flatnonzero(~mask)
        common=int(divergent[0]) if len(divergent) else count
    assert common>=2200 and (first_command is None or first_command>=2200)
    assert first_packet is None or first_packet>2200
    old=base.read(original/"RESULT.json")
    new=base.read(output/"TRAJECTORY_AUDIT.json")
    assert old["passed"] and new["passed"]
    (output/"MATCHED_AXIS_PAIR.json").write_text(json.dumps({
        "matched_native_states":common,"first_command_difference_native":first_command,
        "first_scan_difference_native":first_packet,"axis_memory_outcome":old["classification"],
        "axis_memory_terminal_distance_m":old["terminal_distance_m"],
        "axis_memory_physical_steps":old["physical_steps"],"axis_ablation_audit_passed":True,
    },indent=2)+"\n")


if __name__=="__main__":
    main(Path(sys.argv[1]),sys.argv[2])
