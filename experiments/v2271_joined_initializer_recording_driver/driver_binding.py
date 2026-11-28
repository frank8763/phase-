"""Connect the real dormant driver callbacks to complete recording lifetime."""
from experiments.v2254_normal_support_capture.driver_binding import RecordingGate as PreviousGate,plan
from experiments.v2254_normal_support_capture.normal_contract import Envelope,from_catalog
from experiments.v2255_combined_prefix_reservation.combined import CombinedPrefixReservation
from capture_join import CoupledCapture
from frontier import ScanFrontier

class RecordingGate(PreviousGate):
    def __init__(self,quota,output,*,plan,close_deadline):
        super().__init__(quota,output,plan=plan)
        # Preregistered descriptor bound, not a claim of actual model identity.
        # Bind the real catalog and array descriptor before any exposed native.
        envelope=Envelope(53,(),(),69,480,464)
        self.combined=CombinedPrefixReservation(quota,envelope)
        self.capture=None;self.stop_verified=False;self.close_deadline=close_deadline
    def attach_initial(self,np,initial,counted_native,phase):
        super().attach_initial(np,initial,counted_native,phase)
        actual=from_catalog(self.vehicle.m,self.vehicle.catalog.audit())
        expected=self.combined.envelope
        assert(actual.ngeom,actual.successful_contact_upper,actual.raw_state_row,actual.nplus1_row)==(expected.ngeom,expected.successful_contact_upper,expected.raw_state_row,expected.nplus1_row)
        self.combined.envelope=actual;self.driver_phase=phase
        original=self.recorder.original_step
        def coupled_step(*args,**kwargs):
            token=self.combined.pending;assert token is not None
            try:
                value=original(*args,**kwargs)
                pending=self.capture.update(self.vehicle)
                self.combined.returned(token,rows=len(self.vehicle.rows),actual_pending=pending)
                return value
            except BaseException:
                if self.combined.pending is token:
                    record=self.recorder.active
                    self.combined.native_exception(token,returned_known=record is not None and record['native_status']=='RETURNED')
                raise
        self.recorder.original_step=coupled_step
    def create_capture(self,np,initial):
        self.scan_frontier=ScanFrontier(self.vehicle)
        assert self.capture is None and self.vehicle.count==0
        self.capture=CoupledCapture(self.quota,np,initial,self.combined,deadline=self.close_deadline)
        pending=self.capture.update(self.vehicle)
        self.combined._reserve(self.combined._required(0,pending,2400))
        self.combined.actual_pending=pending
        return self.capture
    def stopped_verified(self,goal):
        assert self.combined.mode==('goal_complete'if goal else'segment_complete')
        self.stop_verified=True
    def before_actual(self):
        self.scan_frontier.healthy()
        super().before_actual();c=self.combined
        if self.driver_phase()=='error_stop':
            if c.mode!='error':c.begin_error_stop()
        else:
            requested=getattr(self.vehicle,'_chain_phase','')
            kind='goal'if requested=='FILTER_ORIGINAL_GOAL_STOP'else'segment'if requested=='FILTER_SEGMENT_COMPLETE_STOP'else'normal'
            if kind in {'goal','segment'} and c.mode=='normal':c.begin_stop(kind);self.stop_verified=False
            elif kind=='normal' and c.mode=='segment_complete':
                c.continue_after_segment(original_stopped_verified=self.stop_verified);self.stop_verified=False
        pending=self.capture.update(self.vehicle)
        previous=c.actual_pending;c.actual_pending=pending
        try:return c.before_native()
        except BaseException:
            c.actual_pending=previous
            raise
    def can_error_stop(self):
        f=getattr(self,'scan_frontier',None)
        return bool(super().can_error_stop() and f is not None and not f.closed and not f.poisoned and not f.active and len(self.vehicle.sensor_rows)==f.seen)

    def seal_actual(self):
        if hasattr(self,"scan_frontier"):self.scan_frontier.close()
        if self.combined.pending is not None:
            record=None if self.recorder is None else self.recorder.active
            self.combined.native_exception(self.combined.pending,returned_known=record is not None and record['native_status']=='RETURNED')
        self.combined.seal_actual(inside_native=False)
        return super().seal_actual()
