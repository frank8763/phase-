"""Freeze the evidence of a zero-step entry failure and close its recovery."""
import argparse
import fcntl
import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2304_narrow_rpp_entry_recovery"
PARENT = ROOT / "runs/v2303_narrow_four_methods"
NORTH = "north_of_vertical_partition"
EAST = "east_of_horizontal_partition_short"
spec = importlib.util.spec_from_file_location(
    "v2303_publisher", ROOT / "experiments/v2303_narrow_four_methods/publish.py")
pub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pub)
SELECTED = [HERE / name for name in ("PROTOCOL.md", "run.py", "publish.py", "queue.sh")]
SELECTED += [OUT / name for name in ("TASKS.json", "PAIRED_INPUTS.json", "ENTRY_FAILURE_BINDING.json",
                                     "FIRST_SOURCE_READBACK_FAILURE.console")]


def closure(task):
    tag = f"phase-v2303-{task.replace('_', '-')}-rpp-20261205"
    return ROOT / "runs" / f"{tag}-transport/REMOTE_CLOSURE.json"


def source():
    assert not (OUT / "SOURCE_READBACK.json").exists()
    original = PARENT / NORTH / "RPP/drive/FAILURE.json"
    failed = pub.read(original)
    original_remote = pub.read(closure(NORTH))
    assert failed["actual_native"] == failed["recorded_native"] == 0
    assert "AMENT_PREFIX_PATH" in failed["error"]
    assert original_remote["git_readback"]["files"][str(original.relative_to(ROOT))] == pub.record.transport.sha(original.read_bytes())
    east = PARENT / EAST / "RPP/drive"
    east_report = pub.read(east / "RESULT.json")
    east_remote = pub.read(closure(EAST))
    assert east_report["normal_native"] > 0 and east_report["final_stop_complete"]
    for audit in ("REPLAY.json", "PAIR_AUDIT.json", "INDEPENDENT_AUDIT.json", "TRACE_AUDIT.json"):
        assert pub.read(east / audit)["passed"]
    assert east_remote["verified_members"] and east_remote["verified_blocks"]
    launch = PARENT / "LAUNCHER_READBACK.json"
    parent_receipt = PARENT / "SOURCE_READBACK.json"
    parent_files = pub.read(parent_receipt)["files"] | pub.read(launch)["files"]
    files = [original, closure(NORTH), closure(EAST), east / "RESULT.json", launch, parent_receipt]
    gate = {
        "original_release": original_remote["release_id"], "corrected_east_release": east_remote["release_id"],
        "preserved_inputs": {str(path.relative_to(ROOT)): pub.record.transport.sha(path.read_bytes()) for path in files},
        "parent_source_files": parent_files,
    }
    inputs = {name: (PARENT / name).read_bytes() for name in ("TASKS.json", "PAIRED_INPUTS.json")}
    inputs["ENTRY_FAILURE_BINDING.json"] = pub.record.transport.encoded(gate)
    for name, data in inputs.items():
        path = OUT / name
        if path.exists():
            assert path.read_bytes() == data, path
        else:
            pub.record.save(path, data)
    pub.record.sync(SELECTED + [launch], "Bind the existing ROS launch receipt for the RPP recovery")
    proof = pub.record.readback(SELECTED + [launch, parent_receipt, original, east / "RESULT.json"])
    pub.record.save(OUT / "SOURCE_READBACK.json", pub.record.transport.encoded(proof))


def close():
    scope = OUT / NORTH / "RPP"
    drive = scope / "drive"
    evidence = [drive / name for name in pub.SMALL_EVIDENCE if (drive / name).is_file()]
    assert any(path.name in pub.TERMINALS for path in evidence)
    receipt = OUT / "SOURCE_READBACK.json"
    pub.record.sync(evidence + [receipt], "Record the RPP narrow north environment recovery")
    extras = SELECTED + [receipt] + [p for p in evidence if p.name in ("TRACE_AUDIT.json", "PAIR_AUDIT.json")]
    pub.record.archive(scope, "phase-v2304-rpp-narrow-north-recovery-20261205", extra=extras)


def main():
    assert os.sched_getaffinity(0) == {5}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("source", "close"))
    args = parser.parse_args()
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        (source if args.stage == "source" else close)()


if __name__ == "__main__":
    main()
