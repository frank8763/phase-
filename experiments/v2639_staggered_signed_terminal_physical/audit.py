"""Reconstruct all reference and correction decisions in the independent auditor."""
from pathlib import Path
import sys

from run import continue_reference, parent_module


if __name__ == "__main__":
    audit = parent_module("audit.py")
    continue_reference(audit.runner)
    audit.main(Path(sys.argv[1]))
