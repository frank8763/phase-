"""Continue the original worker with the recovered source binding."""
from dispatch import EXP, ORIGINAL, load


if __name__ == "__main__":
    worker = load(EXP / ORIGINAL.name / "run.py", "phase_v2754_frozen_first_speed_worker")
    worker.main()
