"""Resume the two unused D101 static slots after the output-path repair."""

from datetime import datetime
import os
from pathlib import Path
import signal
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2858_confirmation_g2_entry import launch as service
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport
from experiments.v2890_confirmation_g3_d101_static_continuation import sequence as static

RUNS, CODE = ROOT / "runs", ROOT / "experiments"
REPAIR = RUNS / "v2893_confirmation_g3_solver_output_binding"
REPAIR_TAG = "phase-v2893-confirmation-g3-solver-output-binding-20261208"
CENSOR = RUNS / "v2890_confirmation_g3_d101_static_rpp"
CENSOR_TAG = "phase-v2890-confirmation-g3-d101-static-rpp-20261208"
OUT = RUNS / HERE.name
ARMS = ((2894, "MPPI"), (2895, "DWA"))


def path(version, method):
    suffix = f"v{version}_confirmation_g3_d101_static_{method.lower()}_output_bound"
    return CODE / suffix, RUNS / suffix, f"phase-{suffix.replace('_', '-')}-20261208"


def verify_censor_and_repair():
    repaired = REPAIR / "drive/RESULT.json"
    proof = inputs.read(static.receipt(REPAIR_TAG))
    assert proof["git_readback"]["files"][str(repaired.relative_to(ROOT))] == inputs.digest(repaired.read_bytes())
    assert inputs.read(repaired)["profile_exact"] and inputs.read(REPAIR / "QUEUE_EXIT")["return_code"] == 0
    original = CENSOR / "drive/FAILURE.json"
    proof = inputs.read(static.receipt(CENSOR_TAG))
    assert proof["git_readback"]["files"][str(original.relative_to(ROOT))] == inputs.digest(original.read_bytes())
    assert inputs.read(original)["classification"] == "technical_censor"
    assert inputs.read(CENSOR / "QUEUE.once")["assignment_id"] == "D101_static__RPP"
    assert (CENSOR / "drive/DECISIONS.jsonl").stat().st_size == 0
    assert not any((RUNS / n / "QUEUE.once").exists() for n in (
        "v2891_confirmation_g3_d101_static_mppi", "v2892_confirmation_g3_d101_static_dwa",
    ))


def prepare(base, record):
    assert not (OUT / "SOURCES_READY.json").exists()
    OUT.mkdir(exist_ok=True)
    files = [HERE / "PROTOCOL.md", HERE / "sequence.py", static.receipt(REPAIR_TAG), static.receipt(CENSOR_TAG)]
    source = inputs.read(REPAIR / "SOURCE_READBACK.json")["files"]
    for arm in ARMS:
        code, scope, _ = path(*arm)
        scope.mkdir(exist_ok=True)
        assert not (scope / "QUEUE.once").exists()
        files.append(code / "check.py")
        if arm[1] == "MPPI":
            grid = scope / "INPUTS/drive/PUBLIC_STATIC_GRID.json"
            grid.parent.mkdir(parents=True, exist_ok=True)
            record.save(grid, static.GRID.read_bytes())
            files.append(grid)
    for file in files:
        source[str(file.relative_to(ROOT))] = inputs.digest(file.read_bytes())
    for name, digest in source.items():
        assert inputs.digest((ROOT / name).read_bytes()) == digest, name
    binding = OUT / "SOURCE_BINDING.json"
    record.save(binding, inputs.encode({"files": source, "original_rpp_censor_preserved": True}))
    with base.locks():
        record.sync([*files, binding], "Register the Phase G3 D101 output-only continuation")
        receipt = record.readback([*files, binding])
        for arm in ARMS:
            _, scope, _ = path(*arm)
            record.save(scope / "SOURCE_READBACK.json", inputs.encode({"files": source, "git": receipt}))
        record.save(OUT / "SOURCES_READY.json", inputs.encode({"commit": receipt["commit"], "remaining_static": 2}))


def main():
    assert os.sched_getaffinity(0) == {5}
    signal.signal(signal.SIGTERM, service.interrupted)
    signal.signal(signal.SIGINT, service.interrupted)
    verify_censor_and_repair()
    static.closed(static.PARENT, static.ANCHOR)
    cutoff = datetime.fromisoformat(inputs.read(static.PARENT / "QUEUE.once")["layout_cutoff_utc"])
    base, record = transport()
    if not (OUT / "SOURCES_READY.json").exists():
        prepare(base, record)
    for version, method in ARMS:
        code, scope, tag = path(version, method)
        assignment = f"D101_static__{method}"
        if not static.receipt(tag).exists():
            if not (scope / "QUEUE_EXIT").exists():
                static.run_capture(base, code, scope, tag.removesuffix("-20261208"), assignment, cutoff)
            static.archive(base, record, assignment, scope, tag)
        static.closed(scope, tag)
    record.save(OUT / "CHECKPOINT.json", inputs.encode({
        "status": "D101_STATIC_CLOSED_WITH_RETAINED_RPP_CENSOR", "development_slots_claimed": 4,
        "old_rpp_censor_retained": True, "held_out_unexecuted": 560,
        "layout_cutoff_utc": cutoff.isoformat(), "next_assignment": "D101_dynamic_A__RP-CCR",
    }))


if __name__ == "__main__":
    main()
