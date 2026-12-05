"""Run a saved-frame check or one matched MPPI development drive."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"runs/v2295_mppi_path_density"
BASE=ROOT/"runs/v2291_comparison_development"
BINARY=OUT/"libphase_mppi_path_density.so"
sys.path.insert(0,str(ROOT/"experiments/v2291_comparison_development"))
import drive

original_reference=drive.check_reference


def reference(task, vehicle):
    scope=drive.OUT
    try:
        drive.OUT=BASE
        return original_reference(task,vehicle)
    finally:
        drive.OUT=scope


def saved_calls(component,task):
    rows=[]
    with (BASE/"open_turn/MPPI/drive/DECISIONS.jsonl").open() as journal:
        for tick in range(0,100,5):
            row=json.loads(next(journal))
            assert row["native_tick"]==tick and row["kind"]=="APPLY"
            rows.append(row["receipt"])
    old=component.BINARY
    batches={}
    for label,binary in (("old_a",old),("old_b",old),("new_a",BINARY),("new_b",BINARY)):
        component.BINARY=binary
        solver=component.Solver(task["path"])
        try:
            values=[]
            for row in rows:
                reply=solver.call(row["body"],row["scan"],task["goal_xy"])
                assert reply["costmap_sha256"]==row["costmap_sha256"]
                assert reply["status"]==0 and reply["forward_domain"],reply
                values.append(reply["command"])
            batches[label]=np.asarray(values)
        finally:
            solver.close()
    proof={
        "saved_frames":len(rows),"physics_steps":0,"all_replies_in_domain":True,
        "old_repeat_max_abs_error":float(np.max(np.abs(batches["old_a"]-batches["old_b"]))),
        "new_repeat_max_abs_error":float(np.max(np.abs(batches["new_a"]-batches["new_b"]))),
        "variant_vs_original_max_abs_delta":float(np.max(np.abs(batches["old_a"]-batches["new_a"]))),
        "replies":{name:value.tolist() for name,value in batches.items()},
    }
    drive.pilot.write(OUT/"FRAME_CHECK.json",proof)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("frames","drive"))
    args=parser.parse_args()
    assert os.sched_getaffinity(0)=={2}
    readback=json.loads((OUT/"SOURCE_READBACK.json").read_text())
    for name,digest in readback["files"].items():
        assert drive.pilot.sha(ROOT/name)==digest,name
    task=json.loads((OUT/"TASKS.json").read_text())["tasks"]["open_turn"]
    online=drive.pilot.load("v2295_online_mppi",ROOT/"experiments/v2290_mppi_common_route/run.py")
    component=sys.modules["check"]
    with (ROOT/"runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT/"runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner,plant):
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.stage=="frames":
            saved_calls(component,task)
            return
        frame_proof=json.loads((OUT/"FRAME_CHECK.json").read_text())
        assert frame_proof["all_replies_in_domain"] and frame_proof["saved_frames"]==20
        component.BINARY=BINARY
        drive.OUT=OUT
        drive.check_reference=reference
        drive.build_solver=lambda method,task,vehicle,output,source:online.OnlineMPPI(task["path"])
        drive.run(task,"MPPI",readback["files"])


if __name__=="__main__":
    main()
