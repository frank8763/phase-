"""Expose the complete original capture contract without changing execution."""
from dispatch import EXP, STARTUP, load


recovery = load(EXP / STARTUP.name / "static_policy.py", "phase_v2691_frozen_clock_recovery")
STOP = recovery.old.STOP
assert STOP == 2200
capture_policy = recovery.capture_policy
execute = recovery.execute
frozen_reference = recovery.frozen_reference
live_query = recovery.live_query
observation_hash = recovery.observation_hash
