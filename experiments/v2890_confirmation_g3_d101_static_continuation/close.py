"""Close the first formal G3 arm exactly once after its service exits."""

import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport

RUNS = ROOT / "runs"
OUT = RUNS / "v2889_confirmation_g3_development_entry"
TAG = "phase-v2889-confirmation-g3-first-development-20261208"


def main():
    assert os.sched_getaffinity(0) == {5}
    proof = RUNS / f"{TAG}-transport/REMOTE_CLOSURE.json"
    assert not proof.exists()
    exit = inputs.read(OUT / "QUEUE_EXIT")
    claim = inputs.read(OUT / "QUEUE.once")
    result_path = OUT / "drive/RESULT.json"
    if not result_path.is_file():
        result_path = OUT / "drive/FAILURE.json"
    result = inputs.read(result_path)
    assert claim["assignment_id"] == result["assignment_id"] == exit["assignment_id"] == "D101_static__RP-CCR"
    assert claim["formal_assignments_claimed"] == 1
    if result["classification"] in ("strict_arrival", "safety_refusal", "bounded_nonarrival"):
        assert result["independent_audit_complete"] and exit["return_code"] == 0
    base, record = transport()
    checkpoint = OUT / "CHECKPOINT.json"
    record.save(checkpoint, inputs.encode({
        "status": "FIRST_G3_DEVELOPMENT_DISPOSITION_RECORDED",
        "assignment_id": claim["assignment_id"], "classification": result["classification"],
        "independent_audit_complete": result.get("independent_audit_complete"),
        "formal_development_claimed": 1, "development_unclaimed": 111, "held_out_unexecuted": 560,
        "layout_cutoff_utc": claim["layout_cutoff_utc"], "record": str(result_path.relative_to(ROOT)),
        "sha256": inputs.digest(result_path.read_bytes()),
    }))
    paper = ROOT / "docs/paper_ras/working_20261126/SUBMISSION_WORKING_DRAFT.md"
    original = paper.read_text()
    sentence = "All 672 assignments are unexecuted."
    assert original.count(sentence) == 1
    paper.write_text(original.replace(sentence, "The held-out assignments remain sealed during development."))
    research = ROOT / "RESEARCH_STATUS.md"
    with research.open("a") as stream:
        stream.write(f"\nV2889 第一正式 G3 开发项 {claim['assignment_id']} 已出队，终态 "
                     f"{result['classification']}，原始记录见 {result_path.relative_to(ROOT)}。"
                     "开发领取 1/112，留出未执行 560/560。下一项按注册顺序为 D101 静态 RPP。\n")
    files = [HERE / "close.py", checkpoint, *sorted((OUT / "drive").glob("*.json"))]
    files.extend(OUT / item for item in ("SOURCE_READBACK.json", "QUEUE.once", "QUEUE_EXIT", "OWNED_CHILD",
                                        "PRIOR_REVIEW_GATE", "SERVICE.console") if (OUT / item).is_file())
    with base.locks():
        record.sync([*files, paper, research], "Record the first actual Phase G3 development disposition")
        record.archive(OUT, TAG, extra=files)
    assert inputs.read(proof)["git_readback"]["files"][str(result_path.relative_to(ROOT))] == inputs.digest(result_path.read_bytes())


if __name__ == "__main__":
    main()
