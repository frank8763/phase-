"""Reconstruct the certified prefix and suffix with the original audit."""
import runpy

from dispatch import EXP


if __name__ == "__main__":
    runpy.run_path(str(EXP / "v2678_prospective_static_four_methods/audit.py"), run_name="__main__")
