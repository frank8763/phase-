"""Synchronize the causal resume receipt and verify the physical branch archive."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2314_short_crossing_branch"
PARENT = ROOT / "runs/v2307_causal_crossing"
HERE = Path(__file__).resolve().parent
CASES = ("visible_crossing_B",)
NAMES = ("RESULT.json", "FAILURE.json", "RESUME_AUDIT.json", "REPLAY.json",
         "CAPABILITY_SUMMARY.json", "INDEPENDENT_AUDIT.json")
spec = importlib.util.spec_from_file_location(
    "phase_transport", ROOT / "experiments/v2283_rpp_parameter_binding/publish.py")
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)
SELECTED = [HERE / name for name in (
    "PROTOCOL.md", "prepare.py", "settings.py", "run.py", "audit.py", "publish.py", "queue.sh",
)] + [OUT / "QUALIFY.json", OUT / "PRELAUNCH_AUDIT_REPAIR.console"]
SELECTED += [path for path in (OUT / f"{case}_RESUME_PREDICTION.npz" for case in CASES) if path.is_file()]


def read(path):
    return json.loads(path.read_text())


def freeze():
    assert not (OUT / "SOURCE_READBACK.json").exists()
    report = read(OUT / "QUALIFY.json")
    assert report["physical_steps"] == 0 and [row["case"] for row in report["courses"]] == list(CASES)
    for row in report["courses"]:
        for name, digest in row["input_sha256"].items():
            assert record.transport.sha((ROOT / name).read_bytes()) == digest
        if row["selected"] is not None:
            path = OUT / f"{row['case']}_RESUME_PREDICTION.npz"
            assert record.transport.sha(path.read_bytes()) == row["selected"]["prediction_sha256"]
    shared = [PARENT / "SOURCE_READBACK.json", PARENT / "PREFLIGHT.json",
              ROOT / "experiments/v2305_crossing_brake/screen.py",
              ROOT / "experiments/v2305_crossing_brake/branch.py",
              ROOT / "experiments/v2310_crossing_persistent_axis/axis.py",
              ROOT / "runs/v2310_crossing_persistent_axis/PREFLIGHT.json",
              ROOT / "runs/v2312_crossing_macro_screen/RESULT.json"]
    record.sync(SELECTED + shared[-3:], "Freeze the Phase short pulse at the causal reference blocked state")
    proof = record.readback(SELECTED + shared)
    record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def close(name):
    scope = OUT / name / "RESUME"
    output = scope / "drive"
    evidence = [output / file for file in NAMES if (output / file).is_file()]
    assert any(path.name in NAMES[:2] for path in evidence)
    receipt = OUT / "SOURCE_READBACK.json"
    record.sync(evidence + [receipt], f"Record the Phase {name} measured restart")
    extras = SELECTED + [receipt] + [path for path in evidence if path.name == "RESUME_AUDIT.json"]
    record.archive(scope, f"phase-v2314-{name.lower().replace('_','-')}-resume-20261205", extra=extras)


def main():
    assert os.sched_getaffinity(0) == {5}
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="stage", required=True)
    commands.add_parser("source")
    commands.add_parser("close").add_argument("case", choices=CASES)
    args = parser.parse_args()
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.stage == "source":
            freeze()
        else:
            close(args.case)


if __name__ == "__main__":
    main()
