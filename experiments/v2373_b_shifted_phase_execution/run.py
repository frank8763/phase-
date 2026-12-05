"""Bind the registered controller and reference entry to the unused physical cases."""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("phase_v2373_registered_entry", ROOT / "experiments/v2371_b_shifted_phase_pairs/run.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)
entry.HERE = HERE
entry.BATCH = ROOT / "runs/v2373_b_shifted_phase_execution"
entry.COMPARISON = HERE / "compare.py"


if __name__ == "__main__":
    entry.main()
