"""Apply the measured north RPP duration screen to the separate south tape."""
import sys

from dispatch import DRIVE, EXP, load


def south_pair():
    south = EXP / "v2746_south_dynamic_paired_transfer"
    original = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(south / "dispatch.py", "south_terminal_config")
        return load(south / "run.py", "south_terminal_pair")
    finally:
        sys.modules["dispatch"] = original


if __name__ == "__main__":
    evaluator = load(EXP / "v2768_refreshed_rpp_terminal_bank/run.py", "south_terminal_saved_evaluator")
    evaluator.DRIVE = DRIVE
    evaluator.load_pair = south_pair
    evaluator.main()
