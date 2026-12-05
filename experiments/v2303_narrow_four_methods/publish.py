"""Publish the fixed four-method scope, or close a terminal record once."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2303_narrow_four_methods"
NARROW = ROOT / "runs/v2292_narrow_development"
TASKS = ("north_of_vertical_partition", "east_of_horizontal_partition_short")
METHODS = ("RPP", "DWA", "MPPI", "RP-CCR")
SELECTED = [HERE / name for name in ("PROTOCOL.md", "run.py", "queue.sh", "publish.py")]
SELECTED += [OUT / name for name in ("TASKS.json", "PAIRED_INPUTS.json")]
TERMINALS = ("RESULT.json", "FAILURE.json")
SMALL_EVIDENCE = TERMINALS + ("PAIR_AUDIT.json", "TRACE_AUDIT.json", "REPLAY.json",
                              "INDEPENDENT_AUDIT.json", "CAPABILITY_SUMMARY.json")
spec = importlib.util.spec_from_file_location(
    "phase_transport", ROOT / "experiments/v2283_rpp_parameter_binding/publish.py")
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)


def read(path):
    return json.loads(path.read_text())


def source():
    assert (NARROW / "TASKS.json").read_bytes() == (OUT / "TASKS.json").read_bytes()
    assert not (OUT / "SOURCE_READBACK.json").exists()
    pairs = {}
    for task in TASKS:
        closure = ROOT / "runs" / f"phase-v2292-{task.replace('_','-')}-20261205-transport/REMOTE_CLOSURE.json"
        remote = read(closure)
        assert remote["verified_members"] > 0 and remote["verified_blocks"] > 0
        reference = NARROW / task / "REFERENCE/drive"
        result = read(reference / "RESULT.json")
        assert result["development_pose_arrival"] and result["final_stop_complete"]
        for name in ("TRACE_AUDIT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json"):
            assert read(reference / name)["passed"]
        paths = [reference / name for name in (
            "RESULT.json", "TRACE_AUDIT.json", "INDEPENDENT_AUDIT.json", "REPLAY.json",
            "vehicle/SETUP.json", "vehicle/INITIAL_STATE.npz", "vehicle/scene_model.mjb",
            "vehicle/SENSORS.json.gz",
        )]
        pairs[task] = {
            "remote_reference_release_id": remote["release_id"],
            "remote_reference_archive_sha256": remote["archive_sha256"],
            "local_inputs": {str(path.relative_to(ROOT)): record.transport.sha(path.read_bytes())
                             for path in paths},
        }

    record.save(OUT / "PAIRED_INPUTS.json", record.transport.encoded(pairs))
    inherited = set()
    for folder in ("v2292_narrow_development", "v2296_rpccr_pose_goal",
                   "v2299_visible_crossing_reference"):
        parent = ROOT / "runs" / folder / "SOURCE_READBACK.json"
        inherited.update(ROOT / name for name in read(parent)["files"])
    record.sync(SELECTED, "Freeze the paired narrow courses for four Phase methods")
    proof = record.readback(SELECTED + list(inherited))
    record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def close(task, method):
    scope = OUT / task / method
    terminal = scope / "drive"
    evidence = [terminal / name for name in SMALL_EVIDENCE if (terminal / name).is_file()]
    assert any(path.name in TERMINALS for path in evidence)
    receipt = OUT / "SOURCE_READBACK.json"
    record.sync(evidence + [receipt], f"Record Phase {method} on {task}")
    extras = SELECTED + [receipt] + [p for p in evidence if p.name in ("TRACE_AUDIT.json", "PAIR_AUDIT.json")]
    record.archive(scope, f"phase-v2303-{task.replace('_','-')}-{method.lower()}-20261205", extra=extras)


def main():
    assert os.sched_getaffinity(0) == {5}
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    commands.add_parser("source")
    close_args = commands.add_parser("close")
    close_args.add_argument("task", choices=TASKS)
    close_args.add_argument("method", choices=METHODS)
    args = parser.parse_args()
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.operation == "source":
            source()
        else:
            close(args.task, args.method)


if __name__ == "__main__":
    main()
