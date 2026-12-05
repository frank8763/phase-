"""Publish the retained-plan qualification and close its new drive once."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sys

from build import BINARY, OUT, ROOT

sys.path.insert(0, str(ROOT / "experiments/v2283_rpp_parameter_binding"))
from publish import archive, readback, save, sync, transport

HERE = Path(__file__).resolve().parent
INPUT = ROOT / "runs/v2285_rpp_brake_reobserve"
RETAIN = [HERE / name for name in (
    "PROTOCOL.md", "build.py", "probe.py", "run_retained.py", "publish_retained.py"
)]
SOURCE = RETAIN + [
    BINARY, OUT / "BUILD_RESULT.json", OUT / "rpp_bridge_retained_plan.cpp",
    OUT / "PROBE.json", OUT / "REPLAY.json"
]


def source():
    inherited = json.loads((INPUT / "SOURCE_READBACK.json").read_text())["files"]
    for name, digest in inherited.items():
        assert transport.sha((ROOT / name).read_bytes()) == digest
    baseline = ROOT / "runs/phase-v2285-rpp-reobserve-20261205-transport/REMOTE_CLOSURE.json"
    assert json.loads(baseline.read_text())["verified_members"] > 0
    assert json.loads((OUT / "PROBE.json").read_text())["passed"]
    assert json.loads((OUT / "REPLAY.json").read_text())["passed"]
    assert not (OUT / "SOURCE_READBACK.json").exists()
    sync(SOURCE, "Retain RPP progress on an unchanged public route")
    save(OUT / "SOURCE_READBACK.json", transport.encoded(
        readback(SOURCE + [ROOT / name for name in inherited])
    ))


def close():
    terminal = OUT / "drive"
    evidence = [terminal / name for name in ("BRAKE_AUDIT.json", "RESULT.json", "FAILURE.json",
                "REPLAY.json", "INDEPENDENT_AUDIT.json", "CAPABILITY_SUMMARY.json")
                if (terminal / name).exists()]
    assert terminal.joinpath("RESULT.json").is_file() or terminal.joinpath("FAILURE.json").is_file()
    paired = ROOT / "runs/v2282_paired_long_horizon/FINAL_PAIRED_READOUT.json"
    check = ROOT / "runs/v2287_common_route_input_check/RESULT.json"
    refusal = ROOT / "runs/v2288_rpp_terminal_refusal/RESULT.json"
    supplements = [
        paired, check, refusal, ROOT / "docs/V2286_RPP_CLOSED_LOOP_20261205.md",
        ROOT / "experiments/v2287_common_route_input_check/check.py",
        ROOT / "experiments/v2288_rpp_terminal_refusal/check.py",
        ROOT / "experiments/v2289_mppi_shared_route_entry/check.py",
        ROOT / "runs/v2289_mppi_shared_route_entry/RESULT.json",
        ROOT / "runs/v2289_mppi_shared_route_entry/CHECK.console",
        ROOT / "experiments/v2283_rpp_parameter_binding/publish.py",
    ]
    sync(evidence + supplements + [Path(__file__)],
         "Close the retained-plan diagnostic and verify common controller inputs")
    extra = RETAIN + supplements + [path for path in evidence if path.name == "BRAKE_AUDIT.json"]
    archive(OUT, "phase-v2286-rpp-retained-plan-20261205", extra=extra)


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
