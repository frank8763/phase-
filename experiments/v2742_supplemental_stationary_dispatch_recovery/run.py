"""Run the original stationary reference worker with the recovery paths."""
from dispatch import ORIGINAL_CODE, load


worker = load(ORIGINAL_CODE / "run.py", "phase_v2742_original_stationary_capture")
certificate_modules, authority = worker.certificate_modules, worker.authority


if __name__ == "__main__":
    worker.main()
