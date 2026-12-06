"""Run one registered dynamic continuation with the shared block schedule."""
from dispatch import ARMS
from block_policy import capture_policy, enable_rpccr


if __name__ == "__main__":
    runner = capture_policy()
    runner.ARMS = ARMS
    enable_rpccr(runner)
    runner.main()
