"""Invoke the archived independent audit without shadowing its run module."""
from pathlib import Path
import sys

from dispatch import LEGACY, load


def verify(drive, key):
    capture = load(LEGACY / "run.py", "phase_v2729_capture_binding")
    audit = capture.bind(key, "audit.py", "phase_v2729_signed_independent_audit")
    previous = sys.modules["dispatch"]
    sys.modules["dispatch"] = audit.runner.common.physical
    try:
        audit.main(drive)
    finally:
        sys.modules["dispatch"] = previous


if __name__ == "__main__":
    drive, key = sys.argv[1:]
    verify(Path(drive), key)
