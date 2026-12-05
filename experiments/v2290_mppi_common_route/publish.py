"""Verify the MPPI source and close its single matched-route diagnostic."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2290_mppi_common_route"
PUBLISH = ROOT / "experiments/v2283_rpp_parameter_binding/publish.py"
spec = importlib.util.spec_from_file_location("phase_archive_transport", PUBLISH)
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)

CODE = [HERE / name for name in ("PROTOCOL.md", "run.py", "publish.py")]
DRIVER = ROOT / "experiments/v2285_rpp_brake_reobserve/run.py"
BINARY = ROOT / "runs/v2281_strong_common_comparison/libphase_mppi_sync_v3.so"
PLUGIN = ROOT / "runs/v931_deadband_consistent_mppi/install/lib/libphase_deadband_mppi.so"
FRONTEND = [
    ROOT / "experiments/v2032_mppi_first_common_parallel/current_map.py",
    ROOT / "experiments/v1344_causal_night_entry/coherent_mppi_causal_params.json",
]
CHECK = ROOT / "runs/v2289_mppi_shared_route_entry/RESULT.json"
TAG = "phase-v2290-mppi-common-route-20261205"


def source():
    old = ROOT / "runs/v2282_paired_long_horizon/route_repair_common_02/SOURCE_READBACK.json"
    inherited = [ROOT / name for name in json.loads(old.read_text())["files"]]
    entry = json.loads(CHECK.read_text())
    assert entry["results"]["initial"]["forward_domain"]
    assert record.transport.sha(BINARY.read_bytes()) == entry["binary_sha256"]
    assert record.transport.sha(PLUGIN.read_bytes()) == entry["plugin_sha256"]
    assert not (OUT / "SOURCE_READBACK.json").exists()
    record.sync(CODE + [DRIVER], "Bind a paired MPPI common-route development runner")
    sources = CODE + [DRIVER, BINARY, CHECK, ROOT / "experiments/v2289_mppi_shared_route_entry/check.py"]
    record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(
        record.readback(sources + inherited + FRONTEND)
    ))


def close():
    terminal = OUT / "drive"
    evidence = [terminal / name for name in ("BRAKE_AUDIT.json", "RESULT.json", "FAILURE.json",
                "REPLAY.json", "INDEPENDENT_AUDIT.json", "CAPABILITY_SUMMARY.json")
                if (terminal / name).exists()]
    assert terminal.joinpath("RESULT.json").is_file() or terminal.joinpath("FAILURE.json").is_file()
    report = ROOT / "docs/V2290_RPP_MPPI_PAIRED_DIAGNOSTIC_20261205.md"
    figure = OUT / "COMMON_02_TRAJECTORIES.png"
    table = OUT / "PAIRED_READOUT.json"
    supplements = [report, figure, table, HERE / "paired_readout.py"]
    record.sync(evidence + supplements + [Path(__file__), ROOT / "RESEARCH_STATUS.md"],
                "Close MPPI on the same public route as the RPP diagnostic")
    extra = CODE + [DRIVER] + supplements + [
        path for path in evidence if path.name == "BRAKE_AUDIT.json"
    ]
    record.archive(OUT, TAG, extra=extra)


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
