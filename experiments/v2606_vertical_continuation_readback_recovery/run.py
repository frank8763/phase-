"""Invoke the frozen physical continuation after readback recovery."""
from dispatch import HERE, PRIOR_CODE, bind_worker, load


if __name__ == "__main__":
    bind_worker(HERE)
    load(PRIOR_CODE / "run.py", "phase_2606_frozen_live_runner").main()
