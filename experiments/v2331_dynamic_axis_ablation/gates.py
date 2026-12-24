"""Axis-memory ablation under a shared range-lattice and recovery contract."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/v2320_range_quantized_crossing"))
from screen import QuantizedGate


class WithoutPersistentAxis(QuantizedGate):
    def observe(self, scan):
        self.x_interval = None
        return super().observe(scan)


GATES = {"AXIS-ABLATION": WithoutPersistentAxis, "RP-CCR-AXIS": QuantizedGate}
