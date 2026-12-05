"""Bind the existing matched controller to the second fixed A reference."""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("phase_v2363_common_pair", ROOT / "experiments/v2357_crossing_a_paired_commitment/run.py")
pair = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pair)
pair.HERE = HERE
pair.OUT = ROOT / "runs/v2363_crossing_a_second_paired_commitment"
pair.PARENT = ROOT / "runs/v2362_crossing_a_second_visible_reference"
pair.REFERENCE = pair.PARENT / "visible_crossing_A/REFERENCE/drive"
OUT, online, ref, PairedGate = pair.OUT, pair.online, pair.ref, pair.PairedGate


if __name__ == "__main__":
    pair.main()
