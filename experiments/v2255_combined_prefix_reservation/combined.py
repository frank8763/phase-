"""One conditional prefix/closure hold, no released gap or second cold token.

This is lifecycle source, not a vehicle or source admission. It deliberately
requires a quiescent caller to finish original capture and Nplus1 together.
No serializer/normal codec change and no expired Source/window renewal.
"""
import os,threading
from dataclasses import dataclass
from experiments.v2254_normal_support_capture.normal_contract import prefix_and_closure_bytes
KEY='canonical-physical-prefix'

@dataclass(frozen=True)
class Proposal:
    sequence:int
    mode:str
    rows:int
    actual_pending:int
    remaining_close:int
    held_upper:int

class CombinedPrefixReservation:
    def __init__(self,quota,envelope):
        assert KEY not in quota.holds and quota.grant is None
        self.quota=quota;self.envelope=envelope
        self.owner=(os.getpid(),threading.get_ident())
        self.mode='normal';self.rows=0;self.actual_pending=262144
        self.stop_left=2200;self.error_left=200;self.sequence=0
        self.pending=None;self.canonical_gap=False;self.closed=False;self.capture_saved=False;self.Nplus1_saved=False
        self._reserve(self._required(self.rows,self.actual_pending,2400))
    def _owner(self):
        assert self.owner==(os.getpid(),threading.get_ident()) and not self.closed
    def _required(self,rows,pending,remaining):
        assert 0<=rows<=60000 and rows+remaining<=60000 and pending>=0
        now=prefix_and_closure_bytes(self.envelope,rows)
        future=prefix_and_closure_bytes(self.envelope,rows+remaining)
        return pending+(future['capture']-now['capture'])+future['Nplus1']+future['arbitrary_failed_appended_frame']
    def _reserve(self,amount):
        # Actual original hold() performs its own snapshot/admission and rolls
        # back the exact previous hold on quota/expired-grant failure.
        old=self.quota.holds.get(KEY)
        try:self.quota.hold(KEY,amount)
        except BaseException:
            assert self.quota.holds.get(KEY)==old
            raise
    def begin_stop(self,kind):
        self._owner();assert self.pending is None and self.mode=='normal'
        assert kind in {'goal','segment'}
        self.mode=kind;self.stop_left=2200
    def begin_error_stop(self):
        self._owner();assert self.pending is None and self.mode in {'normal','goal','segment','segment_complete','goal_complete'}
        self.mode='error';self.error_left=200
    def before_native(self):
        self._owner();assert self.pending is None and self.mode in {'normal','goal','segment','error'}
        if self.mode=='normal':remaining=2400
        elif self.mode=='error':assert self.error_left>0;remaining=self.error_left-1
        else:assert self.stop_left>0;remaining=self.stop_left-1+200
        assert self.rows+1+remaining<=60000
        # Reserve ONE healthy row plus all remaining closure, and independently
        # one arbitrary failed appended frame, BEFORE exposing the callback.
        required=self._required(self.rows,self.actual_pending,remaining+1)
        self._reserve(required)
        proposal=Proposal(self.sequence,self.mode,self.rows,self.actual_pending,remaining,self.quota.holds[KEY])
        self.pending=proposal;self.sequence+=1
        return proposal
    def returned(self,proposal,*,rows,actual_pending):
        self._owner();assert proposal is self.pending and rows==proposal.rows+1
        assert actual_pending>=proposal.actual_pending
        required=self._required(rows,actual_pending,proposal.remaining_close)
        # No quota mutation or grant refresh AFTER native. Keeping the previous
        # full physical hold makes this valid even if the normal grant expires.
        assert required<=proposal.held_upper,'RETURNED_PREFIX_EXCEEDS_PREHELD_COMPLETE_CLOSE'
        self.rows=rows;self.actual_pending=actual_pending;self.pending=None
        if self.mode in {'goal','segment'}:
            self.stop_left-=1
            if self.stop_left==0:self.mode='goal_complete'if self.mode=='goal'else'segment_complete'
        elif self.mode=='error':
            self.error_left-=1
            if self.error_left==0:self.mode='error_complete'
    def continue_after_segment(self,*,original_stopped_verified):
        self._owner();assert self.mode=='segment_complete' and self.pending is None
        assert original_stopped_verified is True
        # Fresh continuation needs genuinely available bytes under the SAME
        # immutable window. If this fails, mode/200 error reserve stay intact.
        self._reserve(self._required(self.rows,self.actual_pending,2400))
        self.mode='normal';self.stop_left=2200;self.error_left=200
    def native_exception(self,proposal,*,returned_known):
        self._owner();assert proposal is self.pending and type(returned_known)is bool
        self.mode='failed_returned'if returned_known else'failed_unknown'
        self.canonical_gap=True
        self.pending=None
        # Sticky technical stop, no second normal/error callback; the separate
        # full failure channel records known/unknown counts, never fabricates.
    def seal_actual(self,*,inside_native):
        self._owner();assert self.pending is None and inside_native is False
        self.mode='sealed'
        self.quota.retire_grant()  # quiescent output only, no future native work
    def save_all(self,save_capture,save_Nplus1):
        self._owner();assert self.mode=='sealed' and not self.capture_saved and not self.Nplus1_saved
        assert not self.canonical_gap,'FAILED_OR_UNKNOWN_NATIVE_CANNOT_FABRICATE_CANONICAL_NPLUS1'
        # Existing serializers must spend this SAME hold, save complete physical
        # capture and Nplus1 without their old early release. Integration must
        # supply both callbacks and original durability/readback verification.
        with self.quota.spend(KEY):
            self.mode='saving_capture'
            save_capture();self.capture_saved=True
            self.mode='saving_Nplus1'
            save_Nplus1();self.Nplus1_saved=True
        self.quota.release(KEY);self.mode='saved';self.closed=True
    def summary(self):
        return dict(mode=self.mode,rows=self.rows,pending=self.pending is not None,
                    held=self.quota.holds.get(KEY),capture_saved=self.capture_saved,Nplus1_saved=self.Nplus1_saved,
                    physical_authority=False,serializer_driver_Source_independent_audit_integrated=False)
