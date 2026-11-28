"""Observe original instance calls, preserving returned and unknown attempts."""
from contextlib import contextmanager

FIELDS = ('qpos', 'qvel', 'ctrl', 'mocap_pos', 'mocap_quat')


def snapshot(data):
    # No conversion, rounding, integration, geometry evaluation or sensor query.
    return dict(time=float(data.time), **{k: getattr(data, k).copy() for k in FIELDS})


class NativeAttempts:
    """Evidence observer only; does not authorize stepping or canonical replay."""

    def __init__(self, vehicle, *, max_attempts):
        if type(max_attempts) is not int or not 1 <= max_attempts <= 60000:
            raise ValueError('BOUNDED_ATTEMPTS_REQUIRED')
        if hasattr(vehicle, '_phase_native_attempt_observer'):
            raise RuntimeError('DUPLICATE_ATTEMPT_OBSERVER')
        self.vehicle = vehicle
        self.maximum = max_attempts
        self.records = []
        self.original_step = vehicle.step
        self.original_native = vehicle.native
        self.active = None
        self.unknown = False
        self.closed = False
        vehicle._phase_native_attempt_observer = self
        vehicle.native = self.native
        vehicle.step = self.step

    def native(self, *args, **kwargs):
        record = self.active
        if record is None or record['native_status'] != 'NOT_CALLED':
            raise RuntimeError('UNSCOPED_OR_MULTIPLE_NATIVE_CALL')
        record['native_status'] = 'INFLIGHT_UNKNOWN'
        self.unknown = True
        # Do not infer that an exception means no integration occurred.
        answer = self.original_native(*args, **kwargs)
        record['native_status'] = 'RETURNED'
        self.unknown = False
        record['immediate_native_state'] = snapshot(self.vehicle.d)
        return answer

    def step(self, *args, **kwargs):
        if self.closed or self.active is not None or self.unknown:
            raise RuntimeError('CLOSED_REENTRANT_OR_UNKNOWN_NATIVE')
        if len(self.records) >= self.maximum:
            raise RuntimeError('ATTEMPT_CAP_REFUSE_BEFORE_NATIVE')
        vehicle = self.vehicle
        record = dict(attempt=len(self.records), native_status='NOT_CALLED',
                      count_before=vehicle.count, canonical_rows_before=len(vehicle.rows),
                      contacts_before=len(vehicle.contacts), before_state=snapshot(vehicle.d),
                      step_returned=False, primary_error=None, observer_error=None)
        self.records.append(record)
        self.active = record
        primary = False
        try:
            answer = self.original_step(*args, **kwargs)
            record['step_returned'] = True
            return answer
        except BaseException as error:
            primary = True
            record['primary_error'] = repr(error)
            raise
        finally:
            try:
                record['after_state'] = snapshot(vehicle.d)
                record['count_after'] = vehicle.count
                record['canonical_rows_after'] = len(vehicle.rows)
                # Preserve every original appended contact row; no truncation.
                record['contacts_appended'] = [list(row) for row in vehicle.contacts[record['contacts_before']:]]
                record['canonical_row_appended'] = len(vehicle.rows) == record['canonical_rows_before'] + 1
                record['requires_failed_step_fullstate_capture'] = (
                    record['native_status'] == 'RETURNED' and not record['canonical_row_appended'])
                record['contact_classification_available'] = bool(record['contacts_appended'])
            except BaseException as error:
                record['observer_error'] = repr(error)
                # Retain the original step failure if both operations fail.
                if not primary:
                    raise
            finally:
                self.active = None

    def summary(self):
        return dict(attempts=len(self.records),
                    returned_native=sum(r['native_status'] == 'RETURNED' for r in self.records),
                    unknown_native=sum(r['native_status'] == 'INFLIGHT_UNKNOWN' for r in self.records),
                    failed_step_missing_canonical_row=sum(r.get('requires_failed_step_fullstate_capture', False) for r in self.records),
                    missing_contact_classifications=sum(r['native_status'] == 'RETURNED' and not r.get('contact_classification_available', False) for r in self.records),
                    canonical_capture_complete_or_replay_authorized=False,
                    physical_or_Source_qualified=False)

    def close(self):
        if self.closed or self.active is not None or self.unknown:
            raise RuntimeError('CLOSE_WITH_UNKNOWN_OR_ACTIVE_NATIVE')
        self.vehicle.step = self.original_step
        self.vehicle.native = self.original_native
        del self.vehicle._phase_native_attempt_observer
        self.closed = True
        return self.summary()
