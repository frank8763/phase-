"""Verify the paired prefix, original RNG and coherent-sampler evidence."""

import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

if __name__ == "__main__":
    drive = Path(sys.argv[1])
    runpy.run_path(str(ROOT / "experiments/v2861_confirmation_g2_d101_rpp/audit.py"), run_name="__main__")
    reply = json.loads((drive / "DECISION.json").read_bytes())
    if reply["selected"] is not None:
        proposal = reply["proposal"]
        assert proposal["seed"]["layout_id"] == "D101" and proposal["seed"]["seeded_before_constructor"]
        assert proposal["coherent_interposition"] and proposal["readonly_runs"] and proposal["solver_calls"] == 1
