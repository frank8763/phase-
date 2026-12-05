"""Run the pose-aware Phase candidate with the unchanged physical driver."""
import fcntl
from functools import partial
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"runs/v2296_rpccr_pose_goal"
BASE=ROOT/"runs/v2291_comparison_development"
sys.path.insert(0,str(ROOT/"experiments/v2291_comparison_development"))
import drive
import rpccr_pose

original_reference=drive.check_reference


def reference(task,vehicle):
    scope=drive.OUT
    try:
        drive.OUT=BASE
        return original_reference(task,vehicle)
    finally:
        drive.OUT=scope


def main():
    assert os.sched_getaffinity(0)=={2}
    manifest=json.loads((OUT/"SOURCE_READBACK.json").read_text())
    for name,digest in manifest["files"].items():
        assert drive.pilot.sha(ROOT/name)==digest,name
    proof=json.loads((OUT/"REGRESSION.json").read_text())
    assert proof["admissible_full_pose_profile"] and all(proof["original_checks_and_pose"].values())
    assert drive.pilot.sha(ROOT/proof["binary_path"])==proof["binary_sha256"]
    task=json.loads((OUT/"TASKS.json").read_text())["tasks"]["open_turn"]
    sys.modules["rpccr_planner"]=SimpleNamespace(
        construct=partial(rpccr_pose.construct,goal_yaw=task["goal_yaw"]))
    drive.OUT=OUT
    drive.check_reference=reference
    with (ROOT/"runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT/"runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner,plant):
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        drive.run(task,"RP-CCR",manifest["files"])


if __name__=="__main__":
    main()
