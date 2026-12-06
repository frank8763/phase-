"""Execute the newly qualified schedule with the unchanged physical reference policy."""
import sys

from dispatch import EXP, KEY, OUT, QUALIFICATION, SCREEN, load


def bind(key, filename, name):
    assert key == KEY
    source = EXP / "v2637_staggered_signed_reference_physical"
    config = load(source / "dispatch.py", f"{name}_inputs")
    config.SCOPE = QUALIFICATION / key / "REFERENCE/drive"
    config.SCREEN = SCREEN
    config.OUT = OUT
    config.CAP = 35000
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = config
        return load(source / filename, name)
    finally:
        sys.modules["dispatch"] = previous


if __name__ == "__main__":
    runner = load(EXP / "v2675_prospective_braked_reference_physical/run.py", "phase_v2681_capture")
    runner.bind = bind
    assert sys.argv[1:] == [KEY.replace("_", "-"), "capture"]
    runner.main()
