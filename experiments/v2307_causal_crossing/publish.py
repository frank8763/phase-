"""Freeze the causal reference and close its physical evidence."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2307_causal_crossing"
SCOPE = OUT / "visible_crossing_B/REFERENCE"
spec = importlib.util.spec_from_file_location(
    "phase_transport", ROOT / "experiments/v2283_rpp_parameter_binding/publish.py")
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)
SELECTED = [HERE / name for name in (
    "PROTOCOL.md", "policy.py", "preflight.py", "run.py", "audit.py", "publish.py", "queue.sh",
)] + [OUT / "PREFLIGHT.json"]
SHARED = (
    "runs/v2305_crossing_brake/SOURCE_READBACK.json",
    "runs/v2306_crossing_resume/SOURCE_READBACK.json",
    "runs/v2306_crossing_resume/QUALIFY.json",
    "experiments/v2306_crossing_resume/qualify.py",
    "experiments/v2305_crossing_brake/screen.py",
    "experiments/v2305_crossing_brake/branch.py",
)
TERMINAL = ("RESULT.json", "FAILURE.json", "TRAJECTORY_AUDIT.json", "REPLAY.json",
            "CAPABILITY_SUMMARY.json", "INDEPENDENT_AUDIT.json")


def source():
    assert json.loads((OUT / "PREFLIGHT.json").read_text())["passed"]
    assert not (OUT / "SOURCE_READBACK.json").exists()
    record.sync(SELECTED, "Freeze the Phase causal crossing reference and brake reserve")
    proof = record.readback(SELECTED + [ROOT / path for path in SHARED])
    record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def close():
    output = SCOPE / "drive"
    evidence = [output / name for name in TERMINAL if (output / name).is_file()]
    assert any(path.name in TERMINAL[:2] for path in evidence)
    receipt = OUT / "SOURCE_READBACK.json"
    record.sync(evidence + [receipt], "Record the Phase causal crossing reference outcome")
    extra = SELECTED + [receipt] + [p for p in evidence if p.name == "TRAJECTORY_AUDIT.json"]
    record.archive(SCOPE, "phase-v2307-causal-crossing-b-20261205", extra=extra)


def main():
    assert os.sched_getaffinity(0) == {5}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("source", "close"))
    stage = parser.parse_args().stage
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        (source if stage == "source" else close)()


if __name__ == "__main__":
    main()
