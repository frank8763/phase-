"""Invoke the archived independent audit with the new frozen paths."""
from pathlib import Path
import sys

from dispatch import AUDIT_SOURCE, load


if __name__ == "__main__":
    drive, key = sys.argv[1:]
    load(AUDIT_SOURCE, "staggered_reference_independent_audit").verify(Path(drive), key)
