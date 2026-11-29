"""Online reservation of the UNCHANGED original APPLIED_JOURNAL.json.

Before each normal native attempt, reserve every recorded row plus that
attempt and a complete 2200+200 closure. During a stop consume that prehold;
never demand an additional future 2400 rows at every stopping tick. The old
encoder, row schema, atomic writer, fsync and byte readback are inherited.
"""
from experiments.v2286_applied_journal_reservation.journal import (
    AppliedJournal as Parent, KEY, journal_bound)


class AppliedJournal(Parent):
    def __init__(self, quota, maximum_native):
        if type(maximum_native) is not int or not 2400 <= maximum_native <= 60000:
            raise ValueError('FULL_ORIGINAL_STOP_AND_ERROR_JOURNAL_CEILING')
        super().__init__(quota, 2400)
        self.maximum_native = maximum_native
        self.close_origin = None

    def check_next(self, row):
        super().check_next(row)
        index = len(self.rows)
        if row['phase'] == 'FILTER_RECEDING_CURRENT':
            required_rows = index+1+2400
            closing = None
        else:
            closing = index if self.close_origin is None else self.close_origin
            required_rows = closing+2400
            if index >= required_rows:
                raise ValueError('COMPLETE_JOURNAL_CLOSURE_RESERVE_EXHAUSTED')
        if required_rows > self.maximum_native:
            raise ValueError('JOURNAL_FULL_STOP_AND_ERROR_MUST_FIT_NATIVE_LIMIT')
        needed = journal_bound(required_rows)
        if needed > self.reserved:
            # Original hold() rolls back on a refused quota/grant. No row has
            # been appended and no native callback has yet been entered.
            self.quota.hold(KEY, needed)
            self.reserved = self.quota.holds[KEY]
        self.close_origin = closing
