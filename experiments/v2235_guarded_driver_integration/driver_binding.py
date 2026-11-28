"""Bootstrap/actual/replay capability separation; no runtime admission here."""
import os
from pathlib import Path
from experiments.v2234_contact_writer_join.writer import ContactDiagnosticSink
from experiments.v2231_all_exception_capture.reserved_sink import KEY,TOTAL,FIELDS
from experiments.v2235_guarded_driver_integration.recorder import ContactExceptionCapture

class PreheldSink(ContactDiagnosticSink):
    def __init__(self,quota,*,output,np,expected_shapes):
        # Adopt the exact hold established before factory, never drop/recreate.
        assert quota.grant is None and quota.holds.get(KEY)==TOTAL
        assert set(expected_shapes)==FIELDS
        self.output=Path(output).resolve();self.quota=quota;self.np=np
        assert self.output.is_relative_to(quota.output)and self.output.is_dir()
        self.shapes={k:tuple(v)for k,v in expected_shapes.items()}
        self.pid=os.getpid();self.boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        self.remaining=TOTAL;self.file_remaining={};self.active=None;self.events=0
        self.poisoned=False;self.receipts=[];self.emitted={};self.debited={};self.write_checks=0

class RecordingGate:
    def __init__(self,quota,output):
        self.quota=quota;self.output=Path(output);self.vehicle=None;self.recorder=None;self.sink=None
        self.original_native=None;self.original_step=None;self.attached=False;self.sealed=False;self.replay_mode=False
        self.monitor_errors=[]
        assert quota.grant is None and KEY not in quota.holds
        quota.hold(KEY,TOTAL)

    def charge(self,path,size):
        if self.sink is not None:return self.sink.charge(path,size)
        return self.quota.charge_write(path,size)

    def blocked(self,*args,**kwargs):raise RuntimeError('UNADMITTED_OR_SEALED_ACTUAL_NATIVE')

    def capture_vehicle(self,vehicle):
        assert self.vehicle is None and vehicle.count==0
        self.vehicle=vehicle;self.original_native=vehicle.native;self.original_step=vehicle.step
        vehicle.native=self.blocked;vehicle.step=self.blocked

    def attach_initial(self,np,initial,counted_native,phase,*,sink_type=PreheldSink,recorder_type=ContactExceptionCapture):
        assert self.vehicle is not None and not self.attached and not self.sealed
        assert self.quota.holds.get(KEY)==TOTAL
        self.quota.retire_grant()
        try:
            self.sink=sink_type(self.quota,output=self.output,np=np,expected_shapes={k:getattr(v,'shape',())for k,v in initial.items()})
            self.vehicle.native=counted_native;self.vehicle.step=self.original_step
            self.recorder=recorder_type(self.vehicle,phase=phase,write_complete_failure=self.sink)
            self.attached=True
        except BaseException:
            self.sealed=True;self.vehicle.native=self.blocked;self.vehicle.step=self.blocked
            raise

    def before_actual(self):
        assert self.attached and not self.sealed and not self.replay_mode
        assert not self.recorder.poisoned and not self.recorder.closed

    def can_error_stop(self):
        return bool(self.attached and not self.sealed and not self.recorder.poisoned and not self.recorder.closed)

    def external_monitor_fault(self,error):
        self.monitor_errors.append(repr(error));self.sealed=True
        if self.recorder is not None:self.recorder.poisoned=True

    def seal_actual(self):
        self.sealed=True
        if self.recorder is not None:self.recorder.close()
        if self.vehicle is not None:self.vehicle.step=self.blocked;self.vehicle.native=self.blocked
        # No future actual/error emission follows this quiescent barrier.
        # Retire only unused reservation, never a baseline/global credit.
        if KEY in self.quota.holds:self.quota.release(KEY)

    def allow_original_replay(self,counted_native,known_actual):
        assert self.attached and self.sealed and self.recorder.active is None
        assert len(self.vehicle.rows)==known_actual and not self.recorder.poisoned
        self.replay_mode=True
        actual_data=self.vehicle.d
        def replay_native(model,data,*args,**kwargs):
            assert self.replay_mode and data is not actual_data,'REPLAY_CANNOT_STEP_ACTUAL_DATA'
            return counted_native(model,data,*args,**kwargs)
        self.vehicle.native=replay_native

    def summary(self):
        return dict(attached=self.attached,actual_sealed=self.sealed,replay_mode=self.replay_mode,
                    monitor_errors=list(self.monitor_errors),
                    observer=None if self.recorder is None else self.recorder.summary(),
                    diagnostic_receipts=[]if self.recorder is None else self.recorder.failure_receipts,
                    actual_driver_Source_completecapacity_replay_auditor_qualified=False)
