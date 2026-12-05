"""Publish the MPPI single-parameter variant and a closed companion trial."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/"runs/v2295_mppi_path_density"
spec=importlib.util.spec_from_file_location("phase_v2295_transport",
    ROOT/"experiments/v2283_rpp_parameter_binding/publish.py")
record=importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)
CODE=[HERE/name for name in ("PROTOCOL.md","audit.py","build.py","run.py","publish.py","queue.sh")]
SNAPSHOT=CODE+[OUT/name for name in ("AUDIT.json","BUILD.json","TASKS.json",
    "registered_parameters.inc","mppi_bridge_v3.cpp","libphase_mppi_path_density.so")]


def source():
    prior=ROOT/"runs/v2291_comparison_development/SOURCE_READBACK.json"
    inherited=[ROOT/name for name in json.loads(prior.read_text())["files"]]
    record.sync(SNAPSHOT,"Freeze one MPPI path-density hypothesis for the retained Phase turn")
    proof=record.readback(SNAPSHOT+inherited)
    record.save(OUT/"SOURCE_READBACK.json",record.transport.encoded(proof))


def close():
    scope=OUT/"open_turn/MPPI"
    terminal=scope/"drive"
    evidence=[terminal/name for name in ("RESULT.json","FAILURE.json","REPLAY.json",
              "CAPABILITY_SUMMARY.json","INDEPENDENT_AUDIT.json","TRACE_AUDIT.json")
              if (terminal/name).exists()]
    assert (terminal/"RESULT.json").exists() or (terminal/"FAILURE.json").exists()
    checks=[OUT/"SOURCE_READBACK.json",OUT/"FRAME_CHECK.json"]
    record.sync(evidence+checks,"Record MPPI tracking with a density-scaled path alignment gate")
    appendices=SNAPSHOT+checks+[p for p in evidence if p.name=="TRACE_AUDIT.json"]
    record.archive(scope,"phase-v2295-mppi-open-turn-20261205",extra=appendices)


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
