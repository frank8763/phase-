"""Use the frozen public-hold and physical reference runtime on joint shifts."""
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
path = ROOT / "experiments/v2381_shifted_crossing_references/run.py"
spec = importlib.util.spec_from_file_location("phase_v2406_unchanged_reference", path)
reference = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reference)
reference.OUT = ROOT / "runs/v2406_joint_crossing_references"


if __name__ == "__main__":
    condition, stage = sys.argv[1:]
    assert condition in {"minus30", "plus30", "entry"} and stage in {"reference", "observation", "preflight"}
    reference.main()
