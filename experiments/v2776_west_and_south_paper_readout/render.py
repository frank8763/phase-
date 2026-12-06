"""Render the west traces and audit the archived equal-budget comparison."""
import json
from pathlib import Path
import sys

from dispatch import EXP, OUT, ROOT, TERMINAL, load


def main():
    plotter = load(EXP / "v2767_refreshed_north_paper_readout/figure.py")
    plotter.main()
    path = OUT / "INPUTS.json"
    inputs = json.loads(path.read_bytes())
    labels = ("rp-ccr", "rp-ccr-axis")
    matched = None
    if all(inputs["arms"][label]["classification"] in TERMINAL for label in labels):
        reference = EXP / "v2735_dynamic_layout_transfer_readout"
        previous = sys.modules["dispatch"]
        try:
            sys.modules["dispatch"] = load(reference / "dispatch.py")
            tape = load(reference / "render.py")
        finally:
            sys.modules["dispatch"] = previous
        matcher = load(EXP / "v2751_supplemental_matched_bound_readout/screen.py")
        drives = [(ROOT / inputs["traces"][label]).parent.parent for label in labels]
        assert all(path.parent == Path(inputs["provenance"]["parent"]) / label for path, label in zip(drives, labels))
        matched = matcher.compare(tape, *drives)
        assert matched["exact_common_native"] >= inputs["root"]
    (OUT / "drive/MATCHED_ADMISSION.json").write_text(json.dumps(matched, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
