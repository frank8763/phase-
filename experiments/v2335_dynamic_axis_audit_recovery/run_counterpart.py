"""Run only the previously unused fixed-axis-memory counterpart."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "experiments/v2331_dynamic_axis_ablation"))
import run_crossing

if __name__ == "__main__":
    assert sys.argv[1:] == []
    run_crossing.OUT = ROOT / "runs/v2335_dynamic_axis_audit_recovery"
    run_crossing.HERE = HERE
    sys.argv[1:] = ["drive", "RP-CCR-AXIS"]
    run_crossing.main()
