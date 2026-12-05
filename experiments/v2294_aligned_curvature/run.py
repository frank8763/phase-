"""Run a curvature-aligned candidate without changing the plant command gate."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2294_aligned_curvature"
REFERENCE_ROOT = ROOT / "runs/v2291_comparison_development"
sys.path.insert(0, str(ROOT / "experiments/v2291_comparison_development"))
import drive


class AlignedDWA(drive.DWA):
    def __init__(self, source):
        super().__init__(source)
        self.config = json.loads((OUT / "DWA_CONFIG.json").read_text())


def prior_reference(task, vehicle):
    root = drive.OUT
    try:
        drive.OUT = REFERENCE_ROOT
        return verified_reference(task, vehicle)
    finally:
        drive.OUT = root


verified_reference = drive.check_reference


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("method", choices=("DWA", "RP-CCR"))
    method = parser.parse_args().method
    assert os.sched_getaffinity(0) == {2}
    freeze = json.loads((OUT / "SOURCE_READBACK.json").read_text())
    for name, digest in freeze["files"].items():
        assert drive.pilot.sha(ROOT / name) == digest, name
    saved = json.loads((OUT / "REGRESSION.json").read_text())
    assert saved["all_regenerated_commands_in_domain"] and all(saved["full_profile_checks"].values())
    assert drive.pilot.sha(ROOT / saved["binary_file"]) == saved["binary_sha256"]
    if method == "RP-CCR":
        import rpccr_aligned
        sys.modules["rpccr_planner"] = rpccr_aligned

    drive.OUT = OUT
    drive.DWA = AlignedDWA
    drive.check_reference = prior_reference
    task = json.loads((OUT / "TASKS.json").read_text())["tasks"]["open_turn"]
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        drive.run(task, method, freeze["files"])


if __name__ == "__main__":
    main()
