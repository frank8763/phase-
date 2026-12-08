"""Check D202's paired prefix and verify the recorded original MPPI engine seed."""

from pathlib import Path
import json
import runpy
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2861_confirmation_g2_d101_rpp import audit as pair

if __name__ == "__main__":
    drive = Path(sys.argv[1])
    # Reuse the tape-equivalence part of the D101 auditor, then delegate
    # causal regeneration to the D202 auditor bound to the frozen layout.
    pair.ROOT = ROOT
    pair.PRIOR = ROOT / "runs/v2866_confirmation_g2_d202_dwa/drive"

    def causal(path, *, run_name):
        target = ROOT / "experiments/v2866_confirmation_g2_d202_dwa/audit.py"
        assert path.name == "audit.py"
        return runpy.run_path(str(target), run_name=run_name)

    class Causal:
        run_path = staticmethod(causal)

    pair.runpy = Causal
    pair.main(drive)
    decision = json.loads((drive / "DECISION.json").read_bytes())
    if decision["selected"] is not None:
        result = decision["proposal"]
        assert result["seed"]["layout_id"] == "D202" and result["seed"]["seeded_before_constructor"]
        assert result["coherent_interposition"] and result["readonly_runs"] and result["solver_calls"] == 1
