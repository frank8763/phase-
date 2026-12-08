"""Audit the dynamic arm against the sealed public D101 qualification prefix."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2896_confirmation_g3_dynamic_audit.audit import main

if __name__ == "__main__":
    anchor = ROOT / "runs/v2872_confirmation_g2_d101_dynamic_rpccr/drive/vehicle"
    main(Path(sys.argv[1]), anchor)
