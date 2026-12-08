"""Bind an authorized held-out arm to the frozen G3 capture implementation."""

import sys
from pathlib import Path

from registration import ROOT, OUT, G3_FINAL, bind_assignment, inputs
from experiments.v2889_confirmation_g3_development_entry import check as arm
from experiments.v2897_confirmation_g3_d101_dynamic_first.check import MeasuredBackend
from experiments.v2903_confirmation_g3_development_blocks import sequence as development


def main(scope):
    gate = inputs.read(OUT / "G3_ENTRY_GATE.json")
    claim = inputs.read(scope / "QUEUE.once")
    settings = inputs.read(scope / "ARM.json")
    assert gate["status"] == "G3_VERIFIED_READY_FOR_REGISTERED_HELDOUT"
    assert gate["frozen_snapshot_sha256"] == inputs.digest(G3_FINAL.read_bytes())
    assert claim["split"] == "held_out" and claim["assignment_id"] == settings["assignment_id"]
    assert claim["formal_assignments_claimed"] == 1
    arm.OUT = scope
    arm.HERE = development.HERE
    arm.ASSIGNMENT = claim["assignment_id"]
    arm.MeasuredBackend = MeasuredBackend
    arm.task_inputs = lambda: bind_assignment(arm.ASSIGNMENT, "held_out")
    arm.main()


if __name__ == "__main__":
    scope = Path(sys.argv[1]).resolve()
    assert scope.parent == ROOT / "runs" and scope.name.startswith("v2905_confirmation_heldout_arm_")
    main(scope)
