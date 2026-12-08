"""Archive G2 aggregate evidence and the new G3 saved-input native handoff."""

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport

RUNS = ROOT / "runs"
SCOPE = RUNS / "v2883_confirmation_g3_mppi_session"
OUT = RUNS / HERE.name
TAG = "phase-v2885-g2-qualification-and-g3-session-20261208"


def main():
    assert os.sched_getaffinity(0) == {5}
    summary = OUT / "RESULT.json"
    native = SCOPE / "drive/RESULT.json"
    assert inputs.read(summary)["g2_count"] == 18
    assert inputs.read(native)["first_reply_exact"] and inputs.read(SCOPE / "QUEUE_EXIT")["return_code"] == 0
    files = [summary, HERE / "PROTOCOL.md", HERE / "readout.py", HERE / "archive.py",
             RUNS / "v2873_confirmation_g2_dynamic_methods/CHECKPOINT.json",
             ROOT / "docs/paper_ras/working_20261126/SUBMISSION_WORKING_DRAFT.md"]
    files.extend(sorted((SCOPE / "drive").iterdir()))
    files.extend(SCOPE / name for name in ("SOURCE_READBACK.json", "QUEUE.once", "QUEUE_EXIT", "OWNED_CHILD",
                                          "SERVICE.console", "CHECK.json", "IPC_CHECK.json"))
    for name, outputs in (("v2884_confirmation_g3_episode_contract", ("CHECK.json", "DRIVE_CHECK.json")),
                          ("v2886_confirmation_g3_development_plan", ("CHECK.json",))):
        files.extend(sorted((ROOT / "experiments" / name).glob("*.py")))
        files.append(ROOT / "experiments" / name / "PROTOCOL.md")
        files.extend(RUNS / name / output for output in outputs)
    base, record = transport()
    with base.locks():
        record.sync([*files, ROOT / "RESEARCH_STATUS.md"], "Close Phase G2 qualifications and verify G3 MPPI session")
        record.archive(SCOPE, TAG, extra=files)
        receipt = inputs.read(RUNS / f"{TAG}-transport/REMOTE_CLOSURE.json")
        for file in (summary, native):
            assert receipt["git_readback"]["files"][str(file.relative_to(ROOT))] == inputs.digest(file.read_bytes())


if __name__ == "__main__":
    main()
