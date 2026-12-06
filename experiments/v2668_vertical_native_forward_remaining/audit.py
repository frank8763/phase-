"""Apply the isolated-name causal audit to one of the five remaining arms."""
from pathlib import Path
import sys

from dispatch import EXP, OUT, RECOVERY, load


if __name__ == "__main__":
    location, phase, method = sys.argv[1:]
    source = EXP / RECOVERY.name
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", "phase_v2667_frozen_dispatch")
        audit = load(source / "run.py", "phase_v2667_frozen_recovery")
    finally:
        sys.modules["dispatch"] = previous
    audit.OUT = OUT
    drive = Path(location)
    audit.audit_record(audit.load_capture(), drive, drive, phase, method)
