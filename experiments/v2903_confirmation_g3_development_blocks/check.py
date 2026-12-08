"""Bind a registered G3 assignment to the measured common driver."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2889_confirmation_g3_development_entry import check as arm
from experiments.v2897_confirmation_g3_d101_dynamic_first.check import MeasuredBackend


def main(scope):
    settings = inputs.read(scope / "ARM.json")
    registered = inputs.read(inputs.DESIGN / "ASSIGNMENTS.json")["assignments"]
    row, = [r for r in registered if r["assignment_id"] == settings["assignment_id"]]
    assert row["split"] == "development"
    arm.OUT = scope
    arm.HERE = HERE
    arm.ASSIGNMENT = row["assignment_id"]
    arm.MeasuredBackend = MeasuredBackend
    arm.main()


if __name__ == "__main__":
    scope = Path(sys.argv[1]).resolve()
    assert scope.parent == ROOT / "runs" and scope.name.startswith("v2903_confirmation_g3_")
    main(scope)
