"""Bind the next registered D101 dynamic development assignment."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2889_confirmation_g3_development_entry import check as arm
from experiments.v2893_confirmation_g3_solver_output_binding.backend import LiveBackend


class MeasuredBackend(LiveBackend):
    def measure(self):
        origin = super().measure()
        return {**origin, "velocity": self.vehicle.d.qvel[:2].tolist()}


if __name__ == "__main__":
    arm.OUT = ROOT / "runs" / HERE.name
    arm.HERE = HERE
    arm.ASSIGNMENT = "D101_dynamic_A__RP-CCR"
    arm.MeasuredBackend = MeasuredBackend
    arm.main()
