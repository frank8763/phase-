"""Reuse the frozen static full-course runtime on the new vertical tasks."""
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("phase_v2395_original_aligned_run", ROOT / "experiments/v2330_static_terminal_alignment/run_aligned.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)
entry.OUT = ROOT / "runs/v2395_vertical_static_comparison"


if __name__ == "__main__":
    task, operation = sys.argv[1:]
    method, _, stage = operation.rpartition("-")
    assert method in entry.METHODS
    sys.argv[1:] = [stage, task, method]
    entry.main()
