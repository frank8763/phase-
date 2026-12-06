"""Run the archived physical reference implementation with the V2728 input binding."""
from dispatch import LEGACY, load


runner = load(LEGACY / "run.py", "phase_v2728_reference_capture")
bind = runner.bind


if __name__ == "__main__":
    runner.main()
