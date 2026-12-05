"""Run the recovery contract through the unchanged Phase physical driver."""
from pathlib import Path

from recovery import ROOT, AdaptiveGate, execute, load

HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2317_crossing_reacquire"
base = load("v2307_reacquire_phys_driver", ROOT / "experiments/v2307_causal_crossing/run.py")
base.HERE = HERE
base.OUT = OUT
base.SCOPE = OUT / "visible_crossing_B/REFERENCE/drive"
base.Gate = AdaptiveGate


def run_recovery(vehicle, gate, output, task):
    return execute(vehicle, gate, output, task, base.current_origin, base.PRIOR.drive.pilot.write)


base.execute = run_recovery

if __name__ == "__main__":
    base.main()
