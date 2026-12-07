"""Bind the existing north comparison runner to the staggered layout."""
import runpy

from dispatch import EXP


if __name__ == "__main__":
    runpy.run_path(str(EXP / "v2748_north_offset_dynamic_paired_transfer/run.py"), run_name="__main__")
