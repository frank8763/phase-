"""Verify frozen V2291 inputs and publish a closed task without rerunning it."""
import argparse
import fcntl
import importlib.util
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2291_comparison_development"
HELPER = ROOT / "experiments/v2283_rpp_parameter_binding/publish.py"
spec = importlib.util.spec_from_file_location("phase_v2291_transport", HELPER)
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)
CODE = [HERE / name for name in ("PROTOCOL.md", "prepare.py", "drive.py", "trace_audit.py", "publish.py")]
ADDED_PINS = [
    "experiments/v2281_strong_common_comparison/rpccr_bridge.py",
    "experiments/v2281_strong_common_comparison/rpccr_planner.py",
    "experiments/v2281_strong_common_comparison/rpccr_search_v1.cpp",
    "experiments/v1676_dwa_bounded_proposal/reference.py",
    "runs/v1675_dwa_reference_intake/upstream/PathPlanning/DynamicWindowApproach/dynamic_window_approach.py",
    "runs/v1806_dwa_common_phase/REFERENCE_CONFIG.json",
    "runs/v2286_rpp_plan_retention/libphase_rpp_sync_retained_plan.so",
    "runs/v931_deadband_consistent_mppi/install/lib/libphase_deadband_mppi.so",
    "experiments/v856_nav2_foundation/vehicle_control.py",
    "experiments/v855_renewal_worker/arena.py",
]


def source():
    prior = ROOT / "runs/v2290_mppi_common_route/SOURCE_READBACK.json"
    dependencies = [ROOT / name for name in json.loads(prior.read_text())["files"]]
    paths = CODE + [OUT / "TASKS.json", *dependencies, *(ROOT / name for name in ADDED_PINS)]
    unpublished = []
    for path in sorted(set(paths)):
        name = str(path.relative_to(ROOT))
        committed = subprocess.run(["git", "show", f"HEAD:{name}"], cwd=ROOT, capture_output=True)
        if committed.returncode or committed.stdout != path.read_bytes():
            unpublished.append(path)
    if unpublished:
        record.sync(unpublished, "Bind exact Phase static development source inputs")
    evidence = record.readback(paths)
    record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(evidence))


def close(task, method):
    scope = OUT / task / method
    terminal = scope / "drive"
    names = ("RESULT.json", "FAILURE.json", "REPLAY.json", "TRACE_AUDIT.json", "INDEPENDENT_AUDIT.json",
             "CAPABILITY_SUMMARY.json")
    results = [terminal / name for name in names if (terminal / name).exists()]
    assert terminal.joinpath("RESULT.json").exists() or terminal.joinpath("FAILURE.json").exists()
    record.sync(results, f"Record the Phase {task} {method} development result")
    appendices = [OUT / "TASKS.json", OUT / "SOURCE_READBACK.json",
                  *[path for path in results if path.name == "TRACE_AUDIT.json"]]
    tag = f"phase-v2291-{task.replace('_','-')}-{method.lower()}-20261205"
    record.archive(scope, tag, extra=CODE + appendices)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("source", "close"))
    parser.add_argument("task", nargs="?", choices=("open_straight", "open_turn"))
    parser.add_argument("method", nargs="?", choices=("REFERENCE", "RPP", "MPPI", "DWA", "RP-CCR"))
    args = parser.parse_args()
    assert os.sched_getaffinity(0) == {5}
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.stage == "source":
            source()
        else:
            close(args.task, args.method)


if __name__ == "__main__":
    main()
