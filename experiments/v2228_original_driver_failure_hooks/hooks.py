"""Driver hook; original errors remain primary, evidence faults block native."""
from pathlib import Path
from experiments.v2227_original_failure_retention.retention import OriginalFailureRetention

class FailureHooks:
    def __init__(self,*,episode_id,output,quota):
        self.episode=episode_id;self.output=Path(output);self.quota=quota
        self.retention=None;self.faults=[];self.poisoned=False;self.vehicle=None

    def bind(self,vehicle,initial):
        assert self.retention is None and self.vehicle is None
        self.vehicle=vehicle
        shape={k:list(getattr(initial[k],'shape',())) for k in ['qpos','qvel','ctrl','mocap_pos','mocap_quat','time']}
        def writer(name,raw):
            # This is intentionally still the original quota-managed path.
            # No unqualified escrow, raw descriptor or grant refresh bypass.
            p=self.output/name;self.quota.admit(2*len(raw)+16384,'RETAIN_ORIGINAL_FAILED_NPZ')
            with p.open('xb')as f:f.write(raw);f.flush()
        self.retention=OriginalFailureRetention(episode_id=self.episode,expected_shapes=shape,write_bytes=writer)

    def before_native(self):
        assert not self.poisoned and self.retention is not None,'FAILED_EVIDENCE_NO_FURTHER_NATIVE'

    def on_step_exception(self,*,phase,before_native,inside):
        # Called while the ORIGINAL exception is active. Do not replace it with
        # an error in retention, schema parsing or output accounting.
        try:
            v=self.vehicle
            if inside:
                raise AssertionError('ORIGINAL_NATIVE_COMPLETION_UNKNOWN')
            if v.count==before_native:return # no returned integration claimed
            assert v.count==before_native+1,'UNEXPECTED_NATIVE_COUNT_ON_FAILURE'
            p=Path(v.out)/'FAILED_NATIVE_STATE.npz'
            assert p.is_file()and not p.is_symlink(),'ORIGINAL_FAILURE_FILE_MISSING'
            raw=p.read_bytes()
            self.retention.retain(raw,phase=phase,before_native=before_native,after_native=v.count,native_status='RETURNED')
        except BaseException as e:
            self.poisoned=True;self.faults.append(dict(stage='ORIGINAL_FAILURE_RETENTION',error=repr(e)))

    def snapshot(self):
        return dict(events=[]if self.retention is None else self.retention.events,
                    secondary_errors=list(self.faults),evidence_poisoned=self.poisoned,
                    original_failure_writer_escrow_qualified=False,
                    failed_native_supplemental_replay_qualified=False,
                    full_capture_or_physical_launch_authorized=False)
