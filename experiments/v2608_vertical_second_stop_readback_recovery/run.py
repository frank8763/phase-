"""Run the frozen second-stop screen under the recovered scope."""
from dispatch import ORIGINAL, bind_worker, load


if __name__ == "__main__":
    bind_worker()
    load(ORIGINAL / "run.py", "phase_2608_recovered_second_stop_screen").main()
