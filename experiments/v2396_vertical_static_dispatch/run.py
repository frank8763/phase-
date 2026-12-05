"""Resolve the service label back to the exact frozen static task name."""
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("phase_v2396_static_runtime", ROOT / "experiments/v2395_vertical_static_comparison/run.py")
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)
original.entry.OUT = ROOT / "runs/v2396_vertical_static_dispatch"


if __name__ == "__main__":
    label, operation = sys.argv[1:]
    method, _, stage = operation.rpartition("-")
    assert method in original.entry.METHODS
    task = label.replace("-", "_")
    assert task in {"north_south_full_pose", "south_north_full_pose"}
    sys.argv[1:] = [stage, task, method]
    original.entry.main()
