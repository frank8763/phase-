"""Use the original shorter static policy on the registered layout."""
import runpy
import sys

import dispatch


if __name__ == "__main__":
    runpy.run_path(str(dispatch.ATTEMPT_SOURCE / "run.py"), run_name="__main__")
