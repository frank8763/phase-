"""Use the original native hold bank at the recovered second stops."""
from dispatch import ORIGINAL, bind_worker, load


if __name__ == "__main__":
    bind_worker()
    load(ORIGINAL / "run.py", "phase_2607_frozen_second_stop_screen").main()
