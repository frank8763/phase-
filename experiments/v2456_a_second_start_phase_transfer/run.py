"""Bind the new live reset to the unchanged second A start policy."""
from dispatch import EXP, load


policy = load(EXP / "v2443_second_a_paired_navigation/run.py")
runner = load(EXP / "v2454_a_causal_phase_seed_last_cell/run.py")
runner.dense, runner.base, runner.ref = policy.dense, policy.base, policy.ref


def execute(vehicle, gate, output, task, arm_dir, audit=None):
    policy.OUT = arm_dir
    return policy.execute(vehicle, gate, output, task, audit)


runner.follow_schedule = execute


def __getattr__(name):
    return getattr(runner, name)


if __name__ == "__main__":
    runner.main()
