"""Reconstruct the staggered-layout outcomes with the frozen north auditor."""
import runpy

from dispatch import EXP


if __name__ == "__main__":
    runpy.run_path(str(EXP / "v2748_north_offset_dynamic_paired_transfer/audit.py"), run_name="__main__")
