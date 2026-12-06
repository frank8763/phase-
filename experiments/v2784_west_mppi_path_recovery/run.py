"""Run the original V2781 entry with a regular input directory."""
import runpy

from dispatch import ORIGINAL


if __name__ == "__main__":
    runpy.run_path(str(ORIGINAL / "run.py"), run_name="__main__")
