"""Read back V2292 source or close an already finished reference record."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2292_narrow_development"
spec = importlib.util.spec_from_file_location("phase_v2292_transport",
    ROOT / "experiments/v2283_rpp_parameter_binding/publish.py")
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)
CODE = [HERE / name for name in ("PROTOCOL.md","prepare.py","run_reference.py","publish.py","queue.sh")]
SNAPSHOT = CODE + [OUT / name for name in ("TASKS.json","GEOMETRY_SCREEN.json","GEOMETRY_SCREEN_V2.json")]
NAMES = ("RESULT.json", "FAILURE.json", "REPLAY.json", "TRACE_AUDIT.json",
         "INDEPENDENT_AUDIT.json", "CAPABILITY_SUMMARY.json")


def source():
    prior = ROOT / "runs/v2291_comparison_development/SOURCE_READBACK.json"
    dependencies = [ROOT / name for name in json.loads(prior.read_text())["files"]]
    record.sync(SNAPSHOT, "Register the Phase narrow-passage reference development tasks")
    proof = record.readback(SNAPSHOT + dependencies)
    record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def close(task):
    scope = OUT / task / "REFERENCE"
    terminal = scope / "drive"
    evidence = [terminal / name for name in NAMES if (terminal / name).is_file()]
    assert (terminal / "RESULT.json").is_file() or (terminal / "FAILURE.json").is_file()
    source_receipt = OUT / "SOURCE_READBACK.json"
    extras = SNAPSHOT + [source_receipt] + [p for p in evidence if p.name == "TRACE_AUDIT.json"]
    ref = source_receipt.relative_to(ROOT)
    existing = record.transport.run(["git", "cat-file", "-e", f"HEAD:{ref}"], check=False)
    if existing.returncode:
        evidence.append(source_receipt)
    record.sync(evidence, f"Record the Phase {task} reference")
    record.archive(scope, f"phase-v2292-{task.replace('_','-')}-20261205", extra=extras)


def main():
    assert os.sched_getaffinity(0) == {5}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("source", "close"))
    parser.add_argument("task", nargs="?")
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
