"""Claim the first dynamic G3 assignment after complete static and audit readback."""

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
from experiments.v2894_confirmation_g3_d101_output_continuation import sequence as corrected

RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
PREP = RUNS / "v2896_confirmation_g3_dynamic_audit/SAVED_FORECAST_CHECK.json"
TAG = "phase-v2897-confirmation-g3-d101-dynamic-first-20261208"
ASSIGNMENT = "D101_dynamic_A__RP-CCR"


def main():
    assert os.sched_getaffinity(0) == {5}
    signal.signal(signal.SIGTERM, service.interrupted)
    signal.signal(signal.SIGINT, service.interrupted)
    static_done = inputs.read(corrected.OUT / "CHECKPOINT.json")
    assert static_done["next_assignment"] == ASSIGNMENT and static_done["old_rpp_censor_retained"]
    corrected.verify_censor_and_repair()
    for arm in corrected.ARMS:
        _, outcome, label = corrected.path(*arm)
        static.closed(outcome, label)
    prepared = inputs.read(PREP)
    assert prepared["passed"] and {row["mode"] for row in prepared["cases"]} == {
        "public_strip", "axis_cells", "periodic_history",
    }
    assert not (OUT / "QUEUE.once").exists()
    OUT.mkdir(exist_ok=True)
    base, record = transport()
    source = inputs.read(corrected.path(*corrected.ARMS[-1])[1] / "SOURCE_READBACK.json")["files"]
    audit_code = ROOT / "experiments/v2896_confirmation_g3_dynamic_audit"
    files = [HERE / "PROTOCOL.md", *sorted(HERE.glob("*.py")), *sorted(audit_code.glob("*.py")),
             audit_code / "PROTOCOL.md", PREP, corrected.OUT / "CHECKPOINT.json"]
    for file in files:
        source[str(file.relative_to(ROOT))] = inputs.digest(file.read_bytes())
    for path, digest in source.items():
        assert inputs.digest((ROOT / path).read_bytes()) == digest, path
    binding = OUT / "SOURCE_BINDING.json"
    record.save(binding, inputs.encode({"files": source}))
    with base.locks():
        record.sync([*files, binding], "Freeze the first Phase G3 dynamic development assignment")
        proof = record.readback([*files, binding])
        record.save(OUT / "SOURCE_READBACK.json", inputs.encode({"files": source, "git": proof}))
    cutoff = datetime.fromisoformat(static_done["layout_cutoff_utc"])
    static.run_capture(base, HERE, OUT, TAG.removesuffix("-20261208"), ASSIGNMENT, cutoff)
    static.archive(base, record, ASSIGNMENT, OUT, TAG)
    static.closed(OUT, TAG)


if __name__ == "__main__":
    main()
