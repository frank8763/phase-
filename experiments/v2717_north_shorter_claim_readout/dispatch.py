"""Extend the archived paired-claim readout to the shorter-commitment wave."""
import importlib.util
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
PREVIOUS = ROOT / "experiments/v2713_north_paired_claim_readout/dispatch.py"


def main():
    spec = importlib.util.spec_from_file_location("phase_north_paired_claim_readout", PREVIOUS)
    readout = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(readout)
    readout.HERE, readout.OUT = HERE, OUT
    readout.WAVE = "phase-v2717-north-shorter-claim-readout"
    readout.REPORT = ROOT / "docs/PHASE_NORTH_DYNAMIC_SHORTER_PAIRED_CLAIMS_20261206.md"
    readout.WAVES = {**readout.WAVES, "Natural reset, 800-step maximum": (
        "v2716_north_matched_shorter_commitment", "phase-v2716-north-matched-shorter-commitment",
    )}
    readout.main()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
