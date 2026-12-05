"""Reconstruct all original observation and braking spans on the new record."""
from pathlib import Path
import sys

import run


if __name__ == "__main__":
    run.dense.entry.OUT = run.OUT
    auditor = run.load(run.EXP / "v2421_a_active_view_capture/audit.py")
    auditor.run = run
    auditor.main(Path(sys.argv[1]))
