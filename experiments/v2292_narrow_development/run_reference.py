"""Run one of the new screened paths using the frozen common static driver."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2292_narrow_development"
sys.path.insert(0, str(ROOT / "experiments/v2291_comparison_development"))
import drive


def main():
    assert os.sched_getaffinity(0) == {2}
    parser = argparse.ArgumentParser(description=__doc__)
    data = json.loads((OUT / "TASKS.json").read_text())
    parser.add_argument("task", choices=tuple(data["tasks"]))
    task = data["tasks"][parser.parse_args().task]
    manifest = json.loads((OUT / "SOURCE_READBACK.json").read_text())
    for path, digest in manifest["files"].items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, path
    assert task["geometric_screen_pass"]
    drive.OUT = OUT
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        drive.run(task, "REFERENCE", manifest["files"])


if __name__ == "__main__":
    main()
