"""Reuse the paired independent auditor with the second A source binding."""
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("phase_v2363_common_audit", ROOT / "experiments/v2357_crossing_a_paired_commitment/audit.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
audit.HERE = HERE


if __name__ == "__main__":
    assert len(sys.argv) == 2
    audit.main(Path(sys.argv[1]))
