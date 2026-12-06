"""Run the frozen independent audit with the same shortened duration."""
from pathlib import Path
import sys

from dispatch import bind_worker, load, physical


if __name__ == "__main__":
    bind_worker(physical.HERE)
    audit = load(physical.HERE / "audit.py", "phase_2602_frozen_audit")
    audit.main(Path(sys.argv[1]), sys.argv[2])
