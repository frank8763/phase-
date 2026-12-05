"""Isolated import probe and unchanged causal restart semantics."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2318_reacquire_entry"
sys.path.insert(0, str(ROOT / "experiments/v2317_crossing_reacquire"))
from recovery import AdaptiveGate, execute
from adaptive import load

base = load("v2307_recovery_physical_main", ROOT / "experiments/v2307_causal_crossing/run.py")
base.HERE = HERE
base.OUT = OUT
base.SCOPE = OUT / "visible_crossing_B/REFERENCE/drive"
base.Gate = AdaptiveGate


def run(vehicle, gate, output, task):
    return execute(vehicle, gate, output, task, base.current_origin, base.PRIOR.drive.pilot.write)


base.execute = run

if __name__ == "__main__":
    if sys.argv[1:] == ["--import-check"]:
        assert callable(base.main)
        subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), "--import-check"], check=True)
        print("ISOLATED_ENTRY_AND_INDEPENDENT_AUDIT_IMPORT_OK MODELS=0 PHYSICAL_STEPS=0")
    else:
        assert sys.argv[1:] == []
        base.main()
