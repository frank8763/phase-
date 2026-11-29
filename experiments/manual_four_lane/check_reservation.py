"""New journal state-machine and auditor compilation checks, no model calls."""
import hashlib
import json
import os
from pathlib import Path

from experiments.manual_four_lane.journal import AppliedJournal
from experiments.v2286_applied_journal_reservation.journal import KEY,journal_bound


class SoftwareQuota:
    """Explicit state-machine fixture; not original quota qualification."""
    def __init__(self):
        self.grant = None
        self.holds = {}
        self.calls = []
        self.refuse = False

    def hold(self,key,size):
        if self.refuse:
            raise ValueError('EXPLICIT_SOFTWARE_INJECTED_HOLD_REFUSAL')
        self.holds[key] = size
        self.calls.append((key,size))


def append(journal,phase):
    row = dict(before_native=len(journal.rows),phase=phase,parked_target=None,
               request=[0.,0.,False],last_ctrl=[0.]*4,integral=0.,applied=False)
    journal.check_next(row)
    journal.rows.append(row)
    row['applied'] = True  # software fixture only; not a physical step


def journal_checks():
    q = SoftwareQuota()
    j = AppliedJournal(q,60000)
    assert j.reserved == journal_bound(2400)
    for i in range(5):
        append(j,'FILTER_RECEDING_CURRENT')
        assert j.reserved == journal_bound(2401+i)
    held, calls = j.reserved,len(q.calls)
    for _ in range(2200):
        append(j,'FILTER_ORIGINAL_GOAL_STOP')
    for _ in range(200):
        append(j,'ERROR_STOP_CLOSURE')
    assert j.reserved == held and len(q.calls) == calls
    try:
        append(j,'ERROR_STOP_CLOSURE')
    except ValueError:
        pass
    else:
        raise AssertionError('SOFTWARE_CLOSURE_2401_ACCEPTED')
    q2 = SoftwareQuota()
    failure = AppliedJournal(q2,60000)
    old = failure.reserved
    q2.refuse = True
    # The original allocation bound rounds to 4 KiB: the first row need not
    # increase the hold. Reach the first real allocation boundary explicitly.
    while journal_bound(len(failure.rows)+1+2400) <= old:
        append(failure,'FILTER_RECEDING_CURRENT')
    before_rows = len(failure.rows)
    try:
        append(failure,'FILTER_RECEDING_CURRENT')
    except ValueError:
        pass
    else:
        raise AssertionError('SOFTWARE_GROWTH_FAILURE_NOT_PROPAGATED')
    assert len(failure.rows) == before_rows and failure.reserved == old and failure.close_origin is None
    q2.refuse = False
    for _ in range(200):
        append(failure,'ERROR_STOP_CLOSURE')
    assert failure.reserved == old
    q3 = SoftwareQuota()
    continuation = AppliedJournal(q3,60000)
    for _ in range(5):append(continuation,'FILTER_RECEDING_CURRENT')
    for _ in range(2200):append(continuation,'FILTER_SEGMENT_COMPLETE_STOP')
    append(continuation,'FILTER_RECEDING_CURRENT')
    assert continuation.close_origin is None
    assert continuation.reserved == journal_bound(2206+2400)
    return dict(software_fixture_rows=2405,closure_hold_unchanged=True,
                rejected_growth_before_row_append=True,retained_200_error_rows_after_refusal=True,
                continuation_reserves_full_new_closure=True,original_quota_not_executed=True,
                original_serialization_layout_unchanged=True)


def main():
    if os.sched_getaffinity(0) != {0}:
        raise ValueError('SOURCE_RESERVATION_SOFTWARE_CHECK_CPU0')
    from experiments.manual_four_lane.auditor_source import all_bodies
    from experiments.manual_four_lane.sccr_source import receipt
    sources = {}
    for method in ('PSF','PCBF','SCCR'):
        sources[method] = {str(p):dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
                           for p,b in all_bodies(method).items()}
    for p in Path(__file__).absolute().parent.glob('*.py'):
        compile(p.read_bytes(),str(p),'exec',dont_inherit=True)
    print(json.dumps(dict(scope='NEW_ONLINE_JOURNAL_STATE_MACHINE_AND_AUDITOR_SOURCE_ONLY',
                         journal=journal_checks(),auditor_bodies=sources,sccr=receipt(),
                         algorithm_starts=0,model_native_replay_scientific_audit=0,formal48=0),sort_keys=True))


if __name__=='__main__':main()
