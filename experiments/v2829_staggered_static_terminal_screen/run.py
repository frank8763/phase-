"""Run the unchanged V2792 saved-root screen on the V2829 source binding."""
import runpy

from dispatch import EXP


if __name__ == "__main__":
    runpy.run_path(str(EXP / "v2792_static_shared_terminal_screen/run.py"), run_name="__main__")
