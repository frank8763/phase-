"""Reuse the identical independent refuge audit for the east phase."""
from pathlib import Path
import sys

from dispatch import EXP, load


if __name__ == "__main__":
    audit = load(EXP / "v2572_vertical_west_actual_upstream_refuge/audit.py", "east_refuge_independent_audit")
    audit.main(Path(sys.argv[1]), sys.argv[2])
