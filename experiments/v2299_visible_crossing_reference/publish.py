"""Freeze the crossing configurations, then independently archive each result."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2299_visible_crossing_reference"
SCREEN = ROOT / "runs/v2297_crossing_feasibility/VISIBLE_CROSSING.json"
SCENE_CODE = ROOT / "experiments/v855_renewal_worker"
spec = importlib.util.spec_from_file_location(
    "v2299_transport", ROOT / "experiments/v2283_rpp_parameter_binding/publish.py"
)
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)
TASKS = ("visible_crossing_A", "visible_crossing_B")
SELECTED = [HERE / name for name in (
    "PROTOCOL.md", "prepare.py", "scene.py", "run.py", "audit.py", "publish.py", "queue.sh",
)] + [OUT / "TASKS.json", SCREEN, ROOT / "experiments/v2297_crossing_feasibility/visible_crossing.py"]
NAMES = ("RESULT.json", "FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
         "CAPABILITY_SUMMARY.json", "TRACE_AUDIT.json", "ACTOR_AUDIT.json")


def source():
    assert not (OUT / "SOURCE_READBACK.json").exists()
    prior = json.loads((ROOT / "runs/v2291_comparison_development/SOURCE_READBACK.json").read_text())
    dependencies = [ROOT / name for name in prior["files"]]
    dependencies += [SCENE_CODE / name for name in (
        "SCENE_CASES.json", "control_contract.py", "dynamic_contact.py", "dynamic_scene.py",
        "exact_footprint.py", "instrumentation.py", "scene_sensors.py", "self_geometry.py",
        "task_planner.py", "task_preflight.py",
    )] + [ROOT / name for name in (
        "current/runner.py", "experiments/v858_nav2_verified/model_patch.py",
        "experiments/phase_cpu_partition/launch.sh", "run_phase.sh", "tools/isolate.py",
    )]
    tasks = json.loads((OUT / "TASKS.json").read_text())
    assert record.transport.sha(SCREEN.read_bytes()) == tasks["screen_sha256"]
    assert record.transport.sha((SCENE_CODE / "dynamic_scene.py").read_bytes()) == tasks["base_scene_sha256"]
    record.sync(SELECTED, "Freeze two Phase visible crossing feasibility witnesses")
    proof = record.readback(SELECTED + dependencies)
    record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def close(task):
    scope = OUT / task / "REFERENCE"
    terminal = scope / "drive"
    evidence = [terminal / name for name in NAMES if (terminal / name).is_file()]
    assert any(path.name in NAMES[:2] for path in evidence)
    receipt = OUT / "SOURCE_READBACK.json"
    record.sync(evidence + [receipt], f"Record the Phase {task} physical feasibility witness")
    extras = SELECTED + [receipt] + [path for path in evidence if path.name in NAMES[-2:]]
    tag = f"phase-v2299-{task.lower().replace('_', '-')}-20261205"
    record.archive(scope, tag, extra=extras)


def main():
    assert os.sched_getaffinity(0) == {5}
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_subparsers(dest="stage", required=True)
    action.add_parser("source")
    action.add_parser("close").add_argument("task", choices=TASKS)
    args = parser.parse_args()
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.stage == "source":
            source()
        else:
            close(args.task)


if __name__ == "__main__":
    main()
