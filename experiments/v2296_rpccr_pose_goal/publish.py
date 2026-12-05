"""Synchronize the pose candidate and close its distinct Phase trace."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/"runs/v2296_rpccr_pose_goal"
spec=importlib.util.spec_from_file_location("v2296_transport",
    ROOT/"experiments/v2283_rpp_parameter_binding/publish.py")
record=importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)
SELECTED=[HERE/name for name in ("PROTOCOL.md","prepare.py","rpccr_pose.py","rpccr_search_v1.cpp",
    "run.py","publish.py","queue.sh")]+[OUT/name for name in ("TASKS.json","REGRESSION.json")]


def source():
    prior=ROOT/"runs/v2294_aligned_curvature/SOURCE_READBACK.json"
    inherited=[ROOT/name for name in json.loads(prior.read_text())["files"]]
    gate=json.loads((OUT/"REGRESSION.json").read_text())
    assert gate["admissible_full_pose_profile"]
    current=SELECTED+[ROOT/gate["binary_path"]]
    record.sync(current,"Freeze the Phase pose-goal branch of RP-CCR")
    proof=record.readback(current+inherited)
    record.save(OUT/"SOURCE_READBACK.json",record.transport.encoded(proof))


def close():
    scope=OUT/"open_turn/RP-CCR"
    terminal=scope/"drive"
    results=[terminal/name for name in ("RESULT.json","FAILURE.json","REPLAY.json",
             "INDEPENDENT_AUDIT.json","CAPABILITY_SUMMARY.json","TRACE_AUDIT.json")
             if (terminal/name).exists()]
    assert (terminal/"RESULT.json").exists() or (terminal/"FAILURE.json").exists()
    receipt=OUT/"SOURCE_READBACK.json"
    record.sync(results+[receipt],"Record Phase RP-CCR with a verified parked goal pose")
    extra=SELECTED+[receipt]+[path for path in results if path.name=="TRACE_AUDIT.json"]
    record.archive(scope,"phase-v2296-rpccr-pose-goal-20261205",extra=extra)


def main():
    assert os.sched_getaffinity(0)=={5}
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("source","close"))
    args=parser.parse_args()
    with (ROOT/"runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT/"runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner,plant):
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        (source if args.stage=="source" else close)()


if __name__=="__main__":
    main()
