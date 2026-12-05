"""Freeze the new adaptive scope and read its real terminal evidence back."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2317_crossing_reacquire"
SCOPE = OUT / "visible_crossing_B/REFERENCE"
spec = importlib.util.spec_from_file_location(
    "phase_transport", ROOT / "experiments/v2283_rpp_parameter_binding/publish.py")
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)
SELECTED = [HERE / name for name in (
    "PROTOCOL.md", "AUTHORIZATION.json", "recovery.py", "preflight.py", "run.py",
    "audit.py", "publish.py", "queue.sh",
)] + [OUT / "PREFLIGHT.json"]
POSTSTOP = [
    ROOT / name for name in (
        "experiments/v2316_adaptive_poststop/PROTOCOL.md",
        "experiments/v2316_adaptive_poststop/screen.py",
        "runs/v2316_adaptive_poststop/RESULT.json",
        "runs/v2316_adaptive_poststop/FRAMES.jsonl",
        "runs/v2316_adaptive_poststop/INITIAL_IMPORT_FAILURE.console",
        "runs/v2316_adaptive_poststop/INITIAL_REST_FILTER_FAILURE.console",
    )
]
BOUND = (
    "experiments/v2315_adaptive_crossing/adaptive.py",
    "experiments/v2315_adaptive_crossing/audit.py",
    "runs/v2315_adaptive_crossing/SOURCE_READBACK.json",
    "experiments/v2310_crossing_persistent_axis/axis.py",
    "experiments/v2307_causal_crossing/policy.py",
    "experiments/v2307_causal_crossing/run.py",
    "experiments/v2306_crossing_resume/qualify.py",
    "experiments/v2305_crossing_brake/branch.py",
    "runs/v2307_causal_crossing/SOURCE_READBACK.json",
    "runs/v2305_crossing_brake/SOURCE_READBACK.json",
    "runs/v2312_crossing_macro_screen/RESULT.json",
)
TERMINALS = ("RESULT.json", "FAILURE.json", "REPLAY.json", "TRAJECTORY_AUDIT.json",
             "CAPABILITY_SUMMARY.json", "INDEPENDENT_AUDIT.json")


def source():
    proof = json.loads((OUT / "PREFLIGHT.json").read_text())
    assert proof["passed"] and proof["physical_steps"] == 0
    assert not (OUT / "SOURCE_READBACK.json").exists()
    for name, expected in proof["input_sha256"].items():
        assert record.transport.sha((ROOT / name).read_bytes()) == expected, name
    record.sync(SELECTED + POSTSTOP, "Freeze the Phase crossing reacquisition policy and saved pause evidence")
    checked = record.readback(SELECTED + POSTSTOP + [ROOT / name for name in BOUND])
    record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(checked))


def close():
    terminal = SCOPE / "drive"
    evidence = [terminal / name for name in TERMINALS if (terminal / name).is_file()]
    assert any(path.name in TERMINALS[:2] for path in evidence)
    receipt = OUT / "SOURCE_READBACK.json"
    record.sync(evidence + [receipt], "Record the Phase B crossing with renewal from the certified brake")
    extra = SELECTED + [receipt] + [p for p in evidence if p.name == "TRAJECTORY_AUDIT.json"]
    record.archive(SCOPE, "phase-v2317-causal-reacquire-crossing-b-20261205", extra=extra)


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
