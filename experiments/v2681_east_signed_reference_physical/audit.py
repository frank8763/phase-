"""Audit the real east-layout tape using the frozen signed-reference audit."""
from pathlib import Path
import sys

from run import bind


if __name__ == "__main__":
    drive, key = sys.argv[1:]
    audit = bind(key, "audit.py", "phase_v2681_audit")
    sys.modules["dispatch"] = audit.runner.common.physical
    audit.main(Path(drive))
