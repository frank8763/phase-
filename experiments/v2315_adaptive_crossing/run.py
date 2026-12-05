"""Execute the adaptive policy through the frozen isolated physical runner."""
from pathlib import Path

from adaptive import ROOT, AdaptiveGate, execute, load

HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2315_adaptive_crossing"
base = load("v2307_original_phys_rollout", ROOT / "experiments/v2307_causal_crossing/run.py")
base.HERE = HERE
base.OUT = OUT
base.SCOPE = OUT / "visible_crossing_B/REFERENCE/drive"
base.Gate = AdaptiveGate


def adaptive_execute(vehicle, gate, output, task):
    return execute(vehicle, gate, output, task, base.current_origin, base.PRIOR.drive.pilot.write)


base.execute = adaptive_execute

if __name__ == "__main__":
    base.main()
