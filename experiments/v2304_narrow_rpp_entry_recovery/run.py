"""Reuse the original paired runner in a distinct technical recovery scope."""
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2304_narrow_rpp_entry_recovery"
PARENT = ROOT / "experiments/v2303_narrow_four_methods/run.py"


def main():
    assert sys.argv[1:] == ["north_of_vertical_partition", "RPP"]
    gate = json.loads((OUT / "ENTRY_FAILURE_BINDING.json").read_text())
    spec = importlib.util.spec_from_file_location("v2303_paired_runner", PARENT)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    for name, digest in gate["preserved_inputs"].items():
        assert runner.drive.pilot.sha(ROOT / name) == digest, name
    for name, digest in gate["parent_source_files"].items():
        assert runner.drive.pilot.sha(ROOT / name) == digest, name
    runner.OUT = OUT
    runner.main()


if __name__ == "__main__":
    main()
