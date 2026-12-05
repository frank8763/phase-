"""Read back V2285 source and preserve the verified terminal record."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2285_rpp_brake_reobserve"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "experiments/v2283_rpp_parameter_binding"))
from publish import archive, readback, save, sync, transport

V2283 = ROOT / "runs/v2283_rpp_parameter_binding"
CODE = [HERE / name for name in ("run.py", "PROTOCOL.md", "publish_recovery.py")]


def source():
    original = json.loads((V2283 / "SOURCE_READBACK.json").read_text())
    excluded = {"experiments/v2283_rpp_parameter_binding/publish.py"}
    inherited = [ROOT / name for name in original["files"] if name not in excluded]
    for path in inherited:
        assert transport.sha(path.read_bytes()) == original["files"][str(path.relative_to(ROOT))]
    closed = ROOT / "runs/phase-v2283-rpp-registered-20261205-transport/REMOTE_CLOSURE.json"
    refusal_checked = ROOT / "runs/v2284_rpp_refusal_analysis/SOLVER.json"
    replay_checked = ROOT / "runs/v2284_rpp_refusal_analysis/REPLAY.json"
    proof = json.loads(closed.read_text())
    assert proof["verified_members"] and proof["verified_blocks"]
    assert not (OUT / "SOURCE_READBACK.json").exists()
    sync(CODE + [ROOT / "experiments/v2283_rpp_parameter_binding/publish.py"],
         "Add bounded braking and fresh-scan recovery for RPP")
    save(OUT / "SOURCE_READBACK.json", transport.encoded(
        readback(inherited + CODE + [refusal_checked, replay_checked])
    ))


def close():
    terminal = OUT / "drive"
    evidence = [terminal / name for name in ("BRAKE_AUDIT.json", "RESULT.json", "FAILURE.json",
                "REPLAY.json", "INDEPENDENT_AUDIT.json", "CAPABILITY_SUMMARY.json")
                if (terminal / name).exists()]
    assert terminal.joinpath("RESULT.json").is_file() or terminal.joinpath("FAILURE.json").is_file()
    sync(evidence, "Record the bounded RPP brake and reobserve diagnostic")
    extra = CODE + [path for path in evidence if path.name == "BRAKE_AUDIT.json"]
    archive(OUT, "phase-v2285-rpp-reobserve-20261205", extra=extra)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("source", "close"))
    stage = parser.parse_args().stage
    assert os.sched_getaffinity(0) == {5}
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        (source if stage == "source" else close)()


if __name__ == "__main__":
    main()
