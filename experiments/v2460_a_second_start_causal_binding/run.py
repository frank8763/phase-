"""Bind each original recorded arm before executing the saved-trace audit."""
from dispatch import CELL, EXP, OUT, load


original = load(EXP / "v2458_a_second_start_audit_recovery/run.py")
original.OUT = OUT
reconstruct = original.audit_arm


def audit_arm(policy, fixture, evaluator, arm, reference):
    policy.dense.entry.OUT = CELL / arm
    return reconstruct(policy, fixture, evaluator, arm, reference)


original.audit_arm = audit_arm


if __name__ == "__main__":
    original.main()
