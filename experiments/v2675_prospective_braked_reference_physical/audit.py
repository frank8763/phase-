"""Re-evaluate every signed motion and braking span on the measured tape."""
from pathlib import Path
import sys

from dispatch import HERE, load


if __name__ == "__main__":
    drive, key = sys.argv[1:]
    capture = load(HERE / "run.py", "phase_v2675_capture_binding")
    audit = capture.bind(key, "audit.py", "phase_v2675_signed_independent_audit")
    sys.modules["dispatch"] = audit.runner.common.physical
    audit.main(Path(drive))
