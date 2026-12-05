"""Reuse the executed V2400 code on its unused assignments only."""
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2403_vertical_grid_remaining"
path = ROOT / "experiments/v2400_vertical_common_grid/run.py"
spec = importlib.util.spec_from_file_location("phase_v2403_fixed_runtime", path)
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)
runtime.OUT = runtime.aligned.OUT = OUT


if __name__ == "__main__":
    label, operation = sys.argv[1:]
    method, _, stage = operation.rpartition("-")
    assert stage in {"drive", "audit"}
    assert label == "south-north-full-pose" or label == "north-south-full-pose" and method in {"DWA", "MPPI"}
    runtime.main()
