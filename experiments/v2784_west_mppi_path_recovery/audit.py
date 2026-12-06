"""Invoke the unchanged independent V2781 audit."""
import runpy

from dispatch import ORIGINAL


if __name__ == "__main__":
    runpy.run_path(str(ORIGINAL / "audit.py"), run_name="__main__")
