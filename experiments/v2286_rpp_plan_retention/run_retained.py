"""Run the frozen brake supervisor against the qualified retained-plan ABI."""
import importlib.util
import json
from pathlib import Path
import sys

from build import BINARY, OUT, ROOT, sha

DRIVER = ROOT / "experiments/v2285_rpp_brake_reobserve/run.py"


def main():
    probe = json.loads((OUT / "PROBE.json").read_text())
    assert probe["passed"] and probe["variants"]["retained"]["bridge_sha256"] == sha(BINARY)
    inputs = json.loads((OUT / "SOURCE_READBACK.json").read_text())["files"]
    assert inputs[str(DRIVER.relative_to(ROOT))] == sha(DRIVER)

    spec = importlib.util.spec_from_file_location("phase_retained_plan_runner", DRIVER)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    # The frozen driver also uses its entry path to re-enter its standalone
    # journal audit. Keep that process bound to this variant and output root.
    runner.__file__ = str(Path(__file__).resolve())
    runner.OUT = OUT
    runner.BRIDGE = BINARY
    return runner.main()


if __name__ == "__main__":
    sys.exit(main())
