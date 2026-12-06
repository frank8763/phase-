"""Reconstruct long-block selection and execution from the exact tape."""
from pathlib import Path
import sys

from dispatch import EXP, OUT, RECOVERY
from block_policy import capture_policy, scoped


if __name__ == "__main__":
    path, phase, method = sys.argv[1:]
    audit = scoped(EXP / RECOVERY.name, "run.py", "phase_v2671_frozen_saved_audit")
    audit.OUT = OUT
    drive = Path(path)
    audit.audit_record(capture_policy(), drive, drive, phase, method)
