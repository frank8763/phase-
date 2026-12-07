"""Execute the original physical static reference with this frozen input."""
from dispatch import LEGACY, load


if __name__ == "__main__":
    load(LEGACY / "run.py", "staggered_reference_measurement").main()
