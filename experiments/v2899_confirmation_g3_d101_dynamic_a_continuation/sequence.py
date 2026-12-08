"""Continue the four unused original D101 dynamic_A slots."""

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
from experiments.v2897_confirmation_g3_d101_dynamic_first import launch as first

RUNS, CODE = ROOT / "runs", ROOT / "experiments"
OUT = RUNS / HERE.name
ARMS = ((2899, "RPP"), (2900, "RP-CCR-AXIS"), (2901, "DWA"), (2902, "MPPI"))


def path(version, method):
    stem = f"v{version}_confirmation_g3_d101_dynamic_a_{method.lower().replace('-', '_')}"
    return CODE / stem, RUNS / stem, f"phase-{stem.replace('_', '-')}-20261208"


def prepare(base, record):
    OUT.mkdir(exist_ok=True)
    source = inputs.read(first.OUT / "SOURCE_READBACK.json")["files"]
    files = [HERE / "PROTOCOL.md", HERE / "sequence.py", static.receipt(first.TAG)]
    for arm in ARMS:
        code, scope, _ = path(*arm)
        scope.mkdir(exist_ok=True)
        assert not (scope / "QUEUE.once").exists()
        files.append(code / "check.py")
        if arm[1] in ("RPP", "MPPI"):
            grid = scope / "INPUTS/drive/PUBLIC_STATIC_GRID.json"
            grid.parent.mkdir(parents=True, exist_ok=True)
            record.save(grid, static.GRID.read_bytes())
            files.append(grid)
    for file in files:
        source[str(file.relative_to(ROOT))] = inputs.digest(file.read_bytes())
    for relative, digest in source.items():
        assert inputs.digest((ROOT / relative).read_bytes()) == digest, relative
    bound = OUT / "SOURCE_BINDING.json"
    record.save(bound, inputs.encode({"files": source}))
    with base.locks():
        record.sync([*files, bound], "Register the remaining Phase G3 D101 dynamic A assignments")
        verified = record.readback([*files, bound])
        for arm in ARMS:
            _, scope, _ = path(*arm)
            record.save(scope / "SOURCE_READBACK.json", inputs.encode({"files": source, "git": verified}))
        record.save(OUT / "SOURCES_READY.json", inputs.encode({"commit": verified["commit"], "assignments": 4}))


def main():
    assert os.sched_getaffinity(0) == {5}
    signal.signal(signal.SIGTERM, service.interrupted)
    signal.signal(signal.SIGINT, service.interrupted)
    static.closed(first.OUT, first.TAG)
    cutoff = datetime.fromisoformat(inputs.read(first.OUT / "QUEUE.once")["layout_cutoff_utc"])
    base, record = transport()
    plan = inputs.read(RUNS / "v2886_confirmation_g3_development_plan/CHECK.json")
    expected = plan["development_batches_in_registered_order"][0]["assignment_ids"][5:9]
    assert expected == [f"D101_dynamic_A__{method}" for _, method in ARMS]
    if not (OUT / "SOURCES_READY.json").is_file():
        prepare(base, record)
    previous = first.OUT, first.TAG
    for arm, assignment in zip(ARMS, expected, strict=True):
        static.closed(*previous)
        code, scope, tag = path(*arm)
        if not static.receipt(tag).exists():
            if not (scope / "QUEUE_EXIT").exists():
                static.run_capture(base, code, scope, tag.removesuffix("-20261208"), assignment, cutoff)
            static.archive(base, record, assignment, scope, tag)
        static.closed(scope, tag)
        previous = scope, tag
    record.save(OUT / "CHECKPOINT.json", inputs.encode({
        "status": "D101_DYNAMIC_A_CLOSED", "initial_static_censor_retained": True,
        "development_claimed": 9, "held_out_unexecuted": 560,
        "layout_cutoff_utc": cutoff.isoformat(), "next_assignment": "D101_dynamic_B__MPPI",
    }))


if __name__ == "__main__":
    main()
