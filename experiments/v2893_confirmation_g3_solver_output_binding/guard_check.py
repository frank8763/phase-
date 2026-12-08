"""Check both solver directories under the frozen Phase filesystem audit hook."""

import importlib.util
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

from backend import HERE, ROOT, LiveBackend

OUT = ROOT / "runs" / HERE.name
PILOT = ROOT / "runtime/mk-mini/experiments/phase_rpccr_p0b3_v1/pilot.py"


def main():
    assert os.sched_getaffinity(0) == {6}
    spec = importlib.util.spec_from_file_location("phase_write_guard", PILOT)
    frozen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(frozen)
    arm = OUT / "GUARD_CHECK_EXACT"
    drive = arm / "drive"
    drive.mkdir(parents=True)
    grid = arm / "INPUTS/drive/PUBLIC_STATIC_GRID.json"
    grid.parent.mkdir(parents=True)
    grid.write_bytes((OUT / "INPUTS/drive/PUBLIC_STATIC_GRID.json").read_bytes())
    frozen.OUT = drive
    sys.addaudithook(frozen.write_guard)
    try:
        (arm / "PUBLIC_SOLVER").mkdir()
    except PermissionError as exc:
        assert "Filesystem mutation outside isolated experiment" in str(exc)
    else:
        raise AssertionError("Frozen guard allowed the original sibling directory")
    for method in ("RPP", "MPPI"):
        vehicle = SimpleNamespace(actor=None)
        with LiveBackend(vehicle, {}, None, {"layout_id": "D101"}, method, arm, {}, None):
            assert (drive / "PUBLIC_SOLVER").is_dir()
    assert (drive / "PUBLIC_SOLVER/MPPI.console").is_file()
    with (drive / "RESULT.json").open("x") as file:
        json.dump({"passed": True, "original_directory_rejected": True, "rpp_and_mppi_directory_checked": True,
                   "models": 0, "native_queries": 0, "formal_assignments": 0}, file)
        file.write("\n")


if __name__ == "__main__":
    main()
