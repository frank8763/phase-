"""Run the frozen V2727 qualification with the V2806 paths."""
import runpy
import sys

from dispatch import REFERENCE_SOURCE


if __name__ == "__main__":
    sys.path.insert(1, str(REFERENCE_SOURCE.parent))
    runpy.run_path(str(REFERENCE_SOURCE), run_name="__main__")
