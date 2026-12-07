"""Use the frozen stationary reference on the new staggered actor phases."""
from dispatch import EXP, load


worker = load(EXP / "v2739_supplemental_stationary_references/run.py", "staggered_stationary_capture")
certificate_modules, authority = worker.certificate_modules, worker.authority


if __name__ == "__main__":
    worker.main()
