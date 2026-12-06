"""Use the audited dynamic-reset worker with the supplementary slot paths."""
from dispatch import ORIGINAL, load


if __name__ == "__main__":
    worker = load(ORIGINAL / "run.py", "phase_v2738_dynamic_zero_worker")
    worker.main()
