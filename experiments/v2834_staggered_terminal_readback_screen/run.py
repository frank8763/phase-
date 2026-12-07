"""Evaluate the original static arc bank in the newly registered output scope."""
import runpy

from dispatch import EXP


if __name__ == "__main__":
    runpy.run_path(str(EXP / "v2792_static_shared_terminal_screen/run.py"), run_name="__main__")
