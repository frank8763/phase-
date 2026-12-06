"""Run the unchanged independent static audit against this arm's reset."""
from pathlib import Path
import runpy
import sys

import dispatch


if __name__ == "__main__":
    dispatch.bind_case(Path(sys.argv[1]).parents[1].name)
    runpy.run_path(str(dispatch.ORIGINAL / "audit.py"), run_name="__main__")
