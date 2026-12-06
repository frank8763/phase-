"""Use the original capture and replay engines for the one continuation."""
from dispatch import EXP, load


if __name__ == "__main__":
    capture = load(EXP / "v2678_prospective_static_four_methods/run.py", "phase_v2691_capture")
    capture.main()
