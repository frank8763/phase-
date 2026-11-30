"""Moving author component only. Compute both expiry times before claiming once."""
import math
import time

AUTHOR_SECONDS = 600


def owner_deadlines(frozen, grant):
    if frozen['author_work_budget_s'] != AUTHOR_SECONDS:
        raise ValueError('FRESH_SOURCE_MUST_DECLARE_600_SECOND_AUTHOR_CAP')
    # Read monotonic first so clock-sampling latency never extends the budget.
    mono, wall = time.monotonic(), time.time()
    cutoff, close = grant['new_vehicle_cutoff_unix'], grant['latest_close_unix']
    seconds = min(AUTHOR_SECONDS, grant['qualification_maximum_seconds'], close - wall)
    if not all(map(math.isfinite, (cutoff, close, seconds))) or wall >= cutoff or seconds <= 0:
        raise TimeoutError('NO_NEW_MOVING_COMPONENT_WINDOW')
    return dict(absolute_deadline_unix=wall+seconds, hard_stop_monotonic=mono+seconds)


def check_remaining(authority):
    for key, now in (('absolute_deadline_unix',time.time()),
                     ('hard_stop_monotonic',time.monotonic())):
        remaining = authority[key] - now
        if not 0 < remaining <= AUTHOR_SECONDS:
            raise ValueError('MOVING_AUTHOR_CLOCK_OUTSIDE_600_SECONDS')


def claim_with_deadlines(frozen, grant, claim_once):
    """Owner calls this after source recovery, identity, budget and lock checks."""
    deadlines = owner_deadlines(frozen, grant)
    check_remaining(deadlines)
    claim_once(dict(deadlines))
    return deadlines
