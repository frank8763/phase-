"""Run the frozen V2666 capture policy in the remaining-arm namespace."""
import sys

from dispatch import EXP, HERE, ORIGINAL, OUT, load


def capture_policy():
    source = EXP / ORIGINAL.name
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", "phase_v2666_frozen_dispatch")
        return load(source / "run.py", "phase_v2666_frozen_capture")
    finally:
        sys.modules["dispatch"] = previous


if __name__ == "__main__":
    assert sys.argv[1] != "east-rpp"
    policy = capture_policy()
    policy.HERE, policy.OUT = HERE, OUT
    policy.main()
