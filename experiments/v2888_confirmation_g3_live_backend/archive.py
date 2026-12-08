"""Read back the exact saved-input G3 worker witness before the first formal claim."""

import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
TAG = "phase-v2888-confirmation-g3-saved-worker-20261208"
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport


def main():
    assert os.sched_getaffinity(0) == {5}
    receipt = RUNS / f"{TAG}-transport/REMOTE_CLOSURE.json"
    assert not receipt.exists()
    result = OUT / "drive/RESULT.json"
    assert inputs.read(result)["profile_exact"] and inputs.read(OUT / "QUEUE_EXIT")["return_code"] == 0
    files = [HERE / "PROTOCOL.md", HERE / "archive.py", *sorted((OUT / "drive").glob("*.json"))]
    files.extend(OUT / name for name in ("SOURCE_READBACK.json", "QUEUE_EXIT", "QUEUE.once", "SERVICE.console"))
    base, record = transport()
    with base.locks():
        record.sync(files, "Archive the exact Phase G3 D101 saved worker check")
        record.archive(OUT, TAG, extra=files)
    assert inputs.read(receipt)["git_readback"]["files"][str(result.relative_to(ROOT))] == inputs.digest(result.read_bytes())


if __name__ == "__main__":
    main()
