"""Run the same independent D101 prefix and causal audit for DWA."""

from pathlib import Path
import runpy

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    runpy.run_path(str(root / "experiments/v2861_confirmation_g2_d101_rpp/audit.py"), run_name="__main__")
