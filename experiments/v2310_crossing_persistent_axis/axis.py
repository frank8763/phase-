"""Intersect causal outer-position intervals for the declared fixed x coordinate."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/v2307_causal_crossing"))
from policy import Gate, KERNEL, SCORER, TIMES, envelope, union_belief


class PersistentGate(Gate):
    def __init__(self, setup):
        super().__init__(setup)
        self.x_interval = None

    def observe(self, scan):
        super().observe(scan)
        if self.estimate is None:
            return
        cells = np.asarray(self.estimate["outer_state_cells"], dtype=float)
        cells = cells[(cells[:, 2, 0] <= 0) & (cells[:, 3, 0] >= 0)]
        assert len(cells), "NO_FIXED_X_VELOCITY_CELL"
        lower, upper = float(cells[:, 0, 0].min()), float(cells[:, 1, 0].max())
        if self.x_interval is not None:
            lower = max(lower, self.x_interval[0])
            upper = min(upper, self.x_interval[1])
        assert lower <= upper, "FIXED_X_HISTORY_EMPTY"
        self.x_interval = (lower, upper)
        cells[:, 0, 0] = np.maximum(cells[:, 0, 0], lower)
        cells[:, 1, 0] = np.minimum(cells[:, 1, 0], upper)
        cells = cells[cells[:, 0, 0] <= cells[:, 1, 0]]
        assert len(cells), "NO_CELL_AFTER_FIXED_X_HISTORY"
        self.estimate["outer_state_cells"] = cells.tolist()
