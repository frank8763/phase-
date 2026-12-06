"""Use the original reset, capture and physical replay at the new signed scope."""
from dispatch import EXP, load


if __name__ == "__main__":
    capture = load(EXP / "v2678_prospective_static_four_methods/run.py", "phase_v2685_capture")
    capture.main()
