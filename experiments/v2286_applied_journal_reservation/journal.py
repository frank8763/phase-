"""Reserve and close the original APPLIED_JOURNAL.json with its original writer."""
import hashlib
import json
import os

from experiments.v2268_source_bound_record_schema.schema import floating

KEY = 'original-applied-journal'
NAME = 'APPLIED_JOURNAL.json'
PHASES = (
    'FILTER_RECEDING_CURRENT', 'FILTER_SEGMENT_COMPLETE_STOP',
    'FILTER_ORIGINAL_GOAL_STOP', 'ERROR_STOP_CLOSURE',
)
FIELDS = {'before_native', 'phase', 'parked_target', 'request', 'last_ctrl', 'integral', 'applied'}
DRIVER_SHA = 'd598127d33f16db1c37c4d686dc8f725d85dd14f6951fc526b0ea0530993e0a1'


def expanded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()


def allocation(size):
    return 2 * ((size + 4095) // 4096) * 4096 + 8192


def journal_bound(attempts):
    assert type(attempts) is int and 0 <= attempts <= 60000
    widest_float = -1.7976931348623157e308
    assert floating(widest_float) == 24
    sample = dict(before_native=59999, phase=max(PHASES, key=len), parked_target=None,
                  request=[widest_float, widest_float, False],
                  last_ctrl=[widest_float] * 4, integral=widest_float, applied=False)
    singleton = len(expanded([sample]))
    # Including singleton outer brackets and newlines per row overcounts
    # the indentation and separator bytes of the same row in a longer list.
    return allocation(3 + attempts * singleton)


def check_row(row, index):
    assert set(row) == FIELDS and type(row['before_native']) is int and row['before_native'] == index
    assert type(row['phase']) is str and row['phase'] in PHASES
    assert row['parked_target'] is None and type(row['applied']) is bool
    request, controls = row['request'], row['last_ctrl']
    assert type(request) is list and len(request) == 3 and type(request[2]) is bool
    assert type(controls) is list and len(controls) == 4
    for value in (*request[:2], *controls, row['integral']):
        floating(value)


class AppliedJournal:
    """Hold before model creation. Keep every attempted row through close."""

    def __init__(self, quota, maximum_native):
        assert type(maximum_native) is int and 0 < maximum_native <= 60000
        assert quota.grant is None and KEY not in quota.holds
        self.quota = quota
        self.rows = []
        self.maximum_native = maximum_native
        self.reserved = journal_bound(maximum_native)
        self.close_attempted = False
        self.quota.hold(KEY, self.reserved)

    def check_next(self, row):
        assert not self.close_attempted and len(self.rows) < self.maximum_native
        assert not self.rows or self.rows[-1]['applied'] is True, 'PREVIOUS_JOURNAL_ATTEMPT_UNRESOLVED'
        check_row(row,len(self.rows))
        assert row['applied'] is False

    def commit(self, save, *, actual_sealed):
        assert actual_sealed is True and not self.close_attempted
        self.close_attempted = True
        assert self.quota.holds[KEY] == self.reserved
        assert KEY not in self.quota.spending and self.quota.expected_external_names == ()
        assert all(row['applied'] for row in self.rows[:-1]), 'EARLIER_JOURNAL_ATTEMPT_UNRESOLVED'
        self.quota.retire_grant()
        assert allocation(len(expanded(self.rows))) <= self.reserved
        # Revalidate the preheld cost with the original all-runs and task
        # quota. No fresh normal grant and no extra room beyond the hold.
        self.quota.admit(0, 'BEFORE_RESERVED_APPLIED_JOURNAL_COMMIT')
        path = self.quota.output / NAME
        for target in (path,path.with_suffix('.json.tmp')):
            try:
                target.lstat()
            except FileNotFoundError:
                continue
            raise AssertionError('JOURNAL_TARGET_ALREADY_PRESENT')
        expected = (json.dumps(self.rows, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n').encode()
        with self.quota.spend(KEY):
            save(NAME,self.rows)
            fd = os.open(path,os.O_RDONLY | os.O_NOFOLLOW)
            try:
                start = os.fstat(fd)
                assert start.st_size == len(expected)
                os.fsync(fd)
                with os.fdopen(fd,'rb',closefd=False) as stream:
                    actual = stream.read(len(expected) + 1)
                assert actual == expected, 'ORIGINAL_APPLIED_JOURNAL_READBACK'
                end = path.lstat()
                assert (start.st_dev,start.st_ino,start.st_mtime_ns,start.st_size) == (
                    end.st_dev,end.st_ino,end.st_mtime_ns,end.st_size)
            finally:
                os.close(fd)
            fd = os.open(path.parent,os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        self.quota.release(KEY)
        return dict(bytes=len(actual),sha256=hashlib.sha256(actual).hexdigest(),attempts=len(self.rows),
                    last_attempt_confirmed=self.rows[-1]['applied'] if self.rows else None)


def driver_source(parent, module):
    """Prepare a future distinct source file. The guarded driver is not run."""
    assert hashlib.sha256(parent).hexdigest() == DRIVER_SHA and module.isidentifier()
    data = parent.decode()
    prefix = '     # V2235 BEGIN ACTUAL_GATE'
    move = data[data.index(prefix):data.index('     journal.append(row);')]
    row = move[move.index('     row=dict('):]
    gate = move[:-len(row)]
    substitutions = (
        (' reserve_independent_audit(quota)\n',
         ' reserve_independent_audit(quota)\n'
         f' from experiments.{module}.journal import AppliedJournal\n'
         " applied_journal=AppliedJournal(quota,limits['maximum_actual_native'])\n"),
        ('journal=[];finish_attempted=False', 'journal=applied_journal.rows;finish_attempted=False'),
        (move, row+'     applied_journal.check_next(row)\n'+gate),
        ("     attempt('JOURNAL_QUIESCENT_FRESH_GRANT',lambda:refresh('COMPLETE_ZERO_TAIL_OR_CLOSURE',ttl=300))\n"
         "     attempt('SAVE_JOURNAL',lambda:save('APPLIED_JOURNAL.json',journal))",
         "     result['applied_journal_receipt']=attempt('SAVE_JOURNAL',lambda:applied_journal.commit(save,actual_sealed=gate.sealed))"),
        ("     if result.get('evidence_saved')and capture.canonical_complete",
         "     if result.get('applied_journal_receipt')and result.get('evidence_saved')and capture.canonical_complete"),
    )
    for old,new in substitutions:
        assert data.count(old)==1
        data=data.replace(old,new)
    return data.encode()
