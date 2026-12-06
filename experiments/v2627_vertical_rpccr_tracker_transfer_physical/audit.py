"""Invoke the verified independent block audit with this phase's exact inputs."""
from pathlib import Path
import sys

from engine import audit_engine


if __name__ == "__main__":
    audit = audit_engine(sys.argv[2])
    sys.modules["dispatch"] = audit.runner.common.physical
    audit.main(Path(sys.argv[1]))
