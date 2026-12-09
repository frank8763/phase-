"""Materialize V2907 outcomes only after all 16 independently sealed layouts."""

import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2907_sccr_direct_pair.actor_binding import hash_file
from experiments.v2907_sccr_direct_pair.capture import PAIR, save
from experiments.v2907_sccr_direct_pair.paired_safety import analyze_safety
from experiments.v2907_sccr_direct_pair.paired_timing import analyze_with_timing


def materialize(registry, ledger):
    layouts = [row["layout_id"] for row in registry["layouts"]]
    if (ledger["registered_layouts"] != 16 or len(layouts) != 16 or ledger["registered_arms"] != 96
            or set(layouts) != set(ledger["layout_sha256"])):
        raise ValueError("V2907 requires all registered layout closures")
    outcomes = []
    for layout in layouts:
        path = PAIR / f"{layout}_FORMAL_CLOSURE.json"
        if hash_file(path) != ledger["layout_sha256"][layout]:
            raise ValueError("V2907 final layout receipt differs")
        registered = [row["assignment_id"] for row in registry["assignments"] if row["layout_id"] == layout]
        closure = inputs.read(path)
        assert closure["layout_id"] == layout and len(registered) == 6
        assert [row["assignment_id"] for row in closure["arms"]] == registered
        for arm in closure["arms"]:
            scope = ROOT / arm["scope"]
            receipt_path = scope / "ESCROW/REMOTE_CLOSURE.json"
            if hash_file(receipt_path) != arm["receipt_sha256"]:
                raise ValueError("V2907 arm has a mismatched independent receipt")
            receipt = inputs.read(receipt_path)
            assert receipt["draft"] and receipt["release_id"] == arm["release_id"]
            assert receipt["verified_members"] > 0 and receipt["verified_blocks"] > 0
            terminal_path = scope / "ESCROW/TERMINAL_READBACK.json"
            assert hash_file(terminal_path) == receipt["terminal_sha256"]
            terminal = inputs.read(terminal_path)
            assert terminal["assignment_id"] == receipt["assignment_id"] == arm["assignment_id"]
            outcomes.append(terminal)
    return outcomes


def main():
    assert os.sched_getaffinity(0) == {6}
    qualification = PAIR / "QUALIFICATION_PASS.json"
    marker = PAIR / "FORMAL_LAYOUTS_CLOSED.json"
    assert inputs.read(qualification)["passed"]
    ledger = inputs.read(marker)
    frozen = PAIR / "SOURCE_READBACK.json"
    source = inputs.read(frozen)
    for name, expected in source["files"].items():
        assert hash_file(ROOT / name) == expected, name
    registry = inputs.read(PAIR / "REGISTRATION.json")
    outcomes = materialize(registry, ledger)
    assert len(outcomes) == len({row["assignment_id"] for row in outcomes}) == 96
    analysis = {**analyze_with_timing(registry, outcomes), "safety": analyze_safety(registry, outcomes),
                "registered_layouts": 16, "registered_task_pairs": 48, "registered_arms": 96}
    directory = PAIR / "FINAL"
    directory.mkdir(exist_ok=True)
    for name, value in (("ANALYSIS.json", analysis), ("OUTCOME_LEDGER.json", outcomes)):
        target = directory / name
        if target.exists():
            assert inputs.read(target) == value
        else:
            save(target, value)
    result = directory / "RESULT.json"
    summary = {"status": "V2907_FINAL_REGISTERED_ANALYSIS_COMPLETE",
               "qualification_sha256": hash_file(qualification), "source_receipt_sha256": hash_file(frozen),
               "all_layouts_closed_sha256": hash_file(marker), "analysis_sha256": hash_file(directory / "ANALYSIS.json"),
               "ledger_sha256": hash_file(directory / "OUTCOME_LEDGER.json")}
    if result.exists():
        assert inputs.read(result) == summary
    else:
        save(result, summary)


if __name__ == "__main__":
    main()
