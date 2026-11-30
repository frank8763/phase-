"""Reserve the canonical compact journal and close it as one new inode."""

import hashlib
import json
import os

from experiments.v2286_applied_journal_reservation.journal import (
    AppliedJournal as Original, KEY, NAME, PHASES, check_row,
)


BLOCK = 4096
MAXIMUM_NATIVE = 60000


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()


WIDEST_FLOAT = -1.7976931348623157e308
WIDEST_ROW = dict(before_native=59999, phase=max(PHASES, key=len), parked_target=None,
                  request=[WIDEST_FLOAT, WIDEST_FLOAT, False], last_ctrl=[WIDEST_FLOAT]*4,
                  integral=WIDEST_FLOAT, applied=False)
assert len(compact(WIDEST_FLOAT)) == 24
ROW_BYTES = len(compact(WIDEST_ROW))


def journal_bound(attempts):
    if type(attempts) is not int or not 0 <= attempts <= MAXIMUM_NATIVE:
        raise ValueError('COMPACT_JOURNAL_NATIVE_RANGE')
    size = 3 + attempts*(ROW_BYTES+1)
    return ((size+BLOCK-1)//BLOCK)*BLOCK+3*BLOCK


class AppliedJournal(Original):
    def __init__(self, quota, maximum_native):
        if (type(maximum_native) is not int or not 2400 <= maximum_native <= MAXIMUM_NATIVE
                or quota.grant is not None or KEY in quota.holds):
            raise ValueError('COMPACT_JOURNAL_COLD_RESERVATION')
        self.quota = quota
        self.rows = []
        self.maximum_native = maximum_native
        self.close_origin = None
        self.close_attempted = False
        self.reserved = journal_bound(2400)
        quota.hold(KEY, self.reserved)

    def check_next(self, row):
        super().check_next(row)
        index = len(self.rows)
        if row['phase'] == 'FILTER_RECEDING_CURRENT':
            required, close_origin = index+1+2400, None
        else:
            close_origin = index if self.close_origin is None else self.close_origin
            required = close_origin+2400
            if index >= required:
                raise ValueError('COMPLETE_JOURNAL_CLOSURE_RESERVE_EXHAUSTED')
        if required > self.maximum_native:
            raise ValueError('JOURNAL_FULL_STOP_AND_ERROR_MUST_FIT_NATIVE_LIMIT')
        needed = journal_bound(required)
        if needed > self.reserved:
            self.quota.hold(KEY, needed)
            self.reserved = self.quota.holds[KEY]
        self.close_origin = close_origin

    def commit(self, *, actual_sealed):
        quota = self.quota
        if (actual_sealed is not True or self.close_attempted or quota.holds[KEY] != self.reserved
                or KEY in quota.spending or quota.expected_external_names != ()):
            raise ValueError('COMPACT_JOURNAL_SINGLE_QUIESCENT_OWNER_REQUIRED')
        self.close_attempted = True
        for index, row in enumerate(self.rows):
            check_row(row, index)
            if index+1 < len(self.rows) and not row['applied']:
                raise ValueError('EARLIER_JOURNAL_ATTEMPT_UNRESOLVED')
        raw = compact(self.rows)+b'\n'
        if len(raw)+3*BLOCK > self.reserved:
            raise ValueError('COMPACT_JOURNAL_EXCEEDS_RESERVATION')
        target = quota.output/NAME
        temporary = target.with_suffix('.json.tmp')
        quota.retire_grant()
        if os.path.lexists(target) or os.path.lexists(temporary):
            raise FileExistsError('FRESH_JOURNAL_TARGET_REQUIRED')
        quota.admit(0, 'BEFORE_RESERVED_APPLIED_JOURNAL_COMMIT')
        with quota.spend(KEY):
            with temporary.open('xb') as stream:
                if stream.write(raw) != len(raw):
                    raise OSError('COMPACT_JOURNAL_SHORT_WRITE')
                stream.flush()
            with temporary.open('rb') as stream:
                os.fsync(stream.fileno())
            temporary.replace(target)
            fd = os.open(target,os.O_RDONLY|os.O_NOFOLLOW)
            with os.fdopen(fd,'rb') as stream:
                before = os.fstat(stream.fileno())
                observed = stream.read(len(raw)+1)
                after = target.lstat()
                identity = lambda st: (st.st_dev,st.st_ino,st.st_mtime_ns,st.st_size)
                if observed != raw or identity(before) != identity(after):
                    raise OSError('ORIGINAL_APPLIED_JOURNAL_READBACK')
            fd = os.open(quota.output,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        quota.release(KEY)
        return dict(bytes=len(observed), sha256=hashlib.sha256(observed).hexdigest(), attempts=len(self.rows),
                    last_attempt_confirmed=self.rows[-1]['applied'] if self.rows else None)
