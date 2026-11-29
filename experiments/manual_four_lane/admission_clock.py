"""Original dual-clock budgets by execution role; never extends a window.

Fresh normal/optimizer work retains 1200 seconds for closing. The existing
driver admits its independent auditor with >600 seconds, so that closure
must not be rejected by the normal-work 1200-second cutoff a second time.
No role here grants source, model, once, replay or audit authority.
"""
import math
import time
from pathlib import Path

MINIMUM={'normal':1200.,'independent_audit':600.}


def require_window(window, *, purpose='normal'):
    if purpose not in MINIMUM:
        raise ValueError('UNDECLARED_EXECUTION_BUDGET_ROLE')
    if window.get('boot_id')!=Path('/proc/sys/kernel/random/boot_id').read_text().strip():
        raise ValueError('ORIGINAL_WINDOW_BOOT_CHANGED')
    for name in ('absolute_deadline_unix','hard_stop_monotonic'):
        if type(window.get(name)) not in (int,float) or not math.isfinite(window[name]):
            raise ValueError('FINITE_ORIGINAL_DUAL_DEADLINES_REQUIRED')
    wall=window['absolute_deadline_unix']-time.time()
    mono=window['hard_stop_monotonic']-time.monotonic()
    remaining=min(wall,mono)
    if remaining<=MINIMUM[purpose]:
        raise ValueError('ORIGINAL_EXECUTION_ROLE_TIME_RESERVE:'+purpose)
    return remaining
