"""Observe every original step exception with bounded transient state memory.

This is an unqualified draft. The supplied sink must be separately bound to a
complete pre-reserved original-output writer; an arbitrary callable is no
physical authority. No original experiment is imported or executed here.
"""
import copy

FIELDS=('qpos','qvel','ctrl','mocap_pos','mocap_quat')

def snapshot(data):
    return dict(time=float(data.time),**{key:getattr(data,key).copy()for key in FIELDS})

def exception_chain(error):
    # Never truncate an exception chain and then describe it as complete.
    result=[];seen=set()
    while error is not None:
        if id(error)in seen or len(result)>=16:
            raise RuntimeError('EXCEPTION_CHAIN_NOT_FINITE_WITHIN_DECLARED_CAP')
        seen.add(id(error));result.append(dict(type=type(error).__qualname__,repr=repr(error)))
        error=error.__cause__ if error.__cause__ is not None else error.__context__
    return result

class AllExceptionCapture:
    def __init__(self,vehicle,*,phase,write_complete_failure,max_calls=60000):
        assert callable(phase)and callable(write_complete_failure)
        assert type(max_calls)is int and 1<=max_calls<=60000
        assert not hasattr(vehicle,'_all_exception_capture'),'DUPLICATE_OBSERVER'
        self.vehicle=vehicle;self.phase=phase;self.write=write_complete_failure
        self.original_step=vehicle.step;self.original_native=vehicle.native
        self.maximum=max_calls;self.calls=0;self.returned=0;self.active=None
        self.poisoned=False;self.closed=False;self.failed_normal=False
        self.error_stop_calls=0;self.failure_receipts=[];self.secondary_errors=[]
        vehicle._all_exception_capture=self
        vehicle.step=self.step;vehicle.native=self.native

    def _allowed(self):
        assert not self.closed and not self.poisoned and self.active is None
        assert self.calls<self.maximum,'ACTUAL_ATTEMPT_CAP_BEFORE_ORIGINAL_STEP'
        phase=self.phase();assert phase in ('normal','error_stop')
        if self.failed_normal:assert phase=='error_stop','NO_NORMAL_AFTER_FAILURE'
        if phase=='error_stop':
            assert self.error_stop_calls<200,'ERRORSTOP_ATTEMPT_CAP_BEFORE_NATIVE'
            self.error_stop_calls+=1
        return phase

    def native(self,*args,**kwargs):
        record=self.active
        assert record is not None and record['native_status']=='NOT_CALLED'
        record['native_status']='INFLIGHT_UNKNOWN';self.poisoned=True
        answer=self.original_native(*args,**kwargs)
        record['native_status']='RETURNED';self.returned+=1
        # Set RETURNED before copying: a copy failure cannot turn a returned
        # original integration into an unexecuted one.
        record['immediate_native_state']=snapshot(self.vehicle.d)
        self.poisoned=False
        return answer

    def step(self,*args,**kwargs):
        phase=self._allowed();v=self.vehicle
        # A failure here is before any original/native call and blocks use.
        self.poisoned=True
        before=snapshot(v.d)
        record=dict(attempt=self.calls,phase=phase,native_status='NOT_CALLED',
                    count_before=v.count,canonical_rows_before=len(v.rows),
                    contacts_before=len(v.contacts),before_state=before,
                    original_step_args=copy.deepcopy(args),
                    original_step_kwargs=copy.deepcopy(kwargs))
        self.calls+=1;self.active=record;self.poisoned=False
        try:
            answer=self.original_step(*args,**kwargs)
        except BaseException as primary:
            # The ORIGINAL propagated exception always remains primary,
            # including an NPZ-write error whose context is the safety error.
            try:
                self._save_failure(record,primary)
            except BaseException as secondary:
                self.poisoned=True;self.secondary_errors.append(repr(secondary))
            finally:self.active=None
            raise
        else:
            self.active=None
            if record['native_status']!='RETURNED':
                self.poisoned=True
                raise RuntimeError('ORIGINAL_STEP_RETURNED_WITHOUT_ONE_KNOWN_NATIVE')
            # Successful normal records are NOT retained as a second trace.
            return answer

    def _save_failure(self,record,primary):
        v=self.vehicle
        self.poisoned=True
        assert len(self.failure_receipts)<2,'FAILURE_EVENT_CAP'
        record['after_state']=snapshot(v.d)
        record['count_after']=v.count;record['canonical_rows_after']=len(v.rows)
        record['contacts_appended']=copy.deepcopy(v.contacts[record['contacts_before']:])
        record['original_exception_chain']=exception_chain(primary)
        record['canonical_row_appended']=len(v.rows)==record['canonical_rows_before']+1
        record['contact_classification_available']=bool(record['contacts_appended'])
        record['canonical_missing_row_not_fabricated']=True
        if record['native_status']=='RETURNED':
            assert 'immediate_native_state'in record,'NO_IMMEDIATE_NATIVE_STATE'
            assert v.count==record['count_before']+1,'RETURNED_NATIVE_COUNT_GAP'
        elif record['native_status']=='NOT_CALLED':
            assert v.count==record['count_before'],'UNEXPLAINED_NATIVE_COUNT_CHANGE'
        # Writer must preserve all arrays/contacts/error bytes or fail. This
        # return value is not runtime/source/replay/scientific qualification.
        receipt=self.write(record)
        assert type(receipt)is dict and receipt.get('complete_original_failure_capture')is True
        self.failure_receipts.append(copy.deepcopy(receipt))
        if record['phase']=='normal':self.failed_normal=True
        if record['native_status']=='INFLIGHT_UNKNOWN':return
        # A second exception (including error-stop) never permits more native.
        if record['phase']=='normal'and len(self.failure_receipts)==1:
            self.poisoned=False

    def close(self):
        assert self.active is None,'CANNOT_CLOSE_ACTIVE_NATIVE'
        self.closed=True
        # Leave guards attached. No unguarded actuator calls after closure.

    def summary(self):
        return dict(original_step_attempts=self.calls,known_native_returned=self.returned,
                    recorded_failure_events=len(self.failure_receipts),
                    error_stop_calls=self.error_stop_calls,poisoned=self.poisoned,
                    secondary_errors=list(self.secondary_errors),
                    original_rows_or_clearances_fabricated=False,
                    physical_Source_writer_replay_auditor_qualified=False)
