"""Run the selected A-start reference using the original reference controls."""
import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("phase_v2356_reference", ROOT / "experiments/v2299_visible_crossing_reference/run.py")
reference = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reference)
reference.OUT = ROOT / "runs/v2356_crossing_a_visible_reference"

if __name__ == "__main__":
    assert sys.argv[1:] == []
    sys.argv[1:] = ["visible_crossing_A"]
    reference.main()
