"""Use the frozen four-method static entry on the registered layout."""
import runpy
import sys

import dispatch


if __name__ == "__main__":
    case, method = dispatch.slot(sys.argv[1])
    dispatch.bind_case(case)
    sys.argv[1] = method.lower()
    runpy.run_path(str(dispatch.ORIGINAL / "run.py"), run_name="__main__")
