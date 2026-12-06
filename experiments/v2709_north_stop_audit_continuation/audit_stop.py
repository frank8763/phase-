"""Load the registered stationary audit without shadowing the historical run module."""
from pathlib import Path
import sys

from dispatch import CODE, load


def original_audit():
    assert "run" not in sys.modules
    sys.modules["run"] = load(CODE / "run.py", "phase_v2709_stationary_capture")
    try:
        return load(CODE / "audit_stop.py", "phase_v2709_stationary_audit")
    finally:
        del sys.modules["run"]


if __name__ == "__main__":
    original_audit().audit(Path(sys.argv[1]), sys.argv[2])
