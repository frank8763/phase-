"""Use the audited dynamic-reset worker with the new staggered opening paths."""
from dispatch import ORIGINAL, load


if __name__ == "__main__":
    worker = load(ORIGINAL / "run.py", "staggered_dynamic_zero_worker")
    worker.main()
