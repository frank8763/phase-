"""Audit with the same frozen shorter policy as capture."""
import runpy

import dispatch


if __name__ == "__main__":
    runpy.run_path(str(dispatch.ATTEMPT_SOURCE / "audit.py"), run_name="__main__")
