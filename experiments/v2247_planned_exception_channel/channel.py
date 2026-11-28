"""Same-format exceptional channel; cold plan, no physical runtime entry."""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib,json,os
from pathlib import Path
from experiments.v2231_all_exception_capture.reserved_sink import FIELDS,KEY,BLOCK,block
from experiments.v2234_contact_writer_join.writer import STATES
from experiments.v2233_raw_contact_diagnostics.metadata_bits import decode
from experiments.v2234_contact_writer_join.writer import ContactDiagnosticSink
from experiments.v2233_raw_contact_diagnostics.metadata_bits import encode

def encoded(value):return json.dumps(encode(value),separators=(',',':'),allow_nan=False).encode()+b'\n'

@dataclass(frozen=True)
class Plan:
    ngeom:int
    contact_upper:int
    raw_row_bytes:int
    appended_row_bytes:int
    metadata_upper:int
    reservation:int
    catalog_upper:int
    error_text_upper:int
    fixed_upper:int
    npz_file_cap:int=262144
    production_qualified:bool=False

def plan(ngeom,*,catalog_upper,error_text_upper,fixed_upper=65536):
    assert type(ngeom)is int and 1<=ngeom<=53
    assert all(type(n)is int and n>=0 for n in (catalog_upper,error_text_upper,fixed_upper))
    # Header-bound public API maximum, all geom pairs; no favorable mask pruning.
    maximum=ngeom*(ngeom-1)//2*50
    raw=dict(geom1=52,geom2=52,distance_f64_bits='f'*16,position_f64_bits=['f'*16]*3)
    raw_bytes=len(encoded([raw]))-len(encoded([]))+1
    old=(52,52,'robot_obstacle_penetration',float('-inf'))
    old_bytes=len(encoded([old]))-len(encoded([]))+1
    metadata=3*maximum*raw_bytes+maximum*old_bytes+catalog_upper+error_text_upper+fixed_upper
    reservation=block(metadata)+BLOCK+4*262144
    assert reservation<234881024,'EXCEPTION_ONLY_PLAN_EXCEEDS_ORIGINAL_TASK_CAP'
    return Plan(ngeom,maximum,raw_bytes,old_bytes,metadata,reservation,catalog_upper,error_text_upper,fixed_upper)

class PlannedFailureSink(ContactDiagnosticSink):
    def __init__(self,quota,*,output,np,expected_shapes,plan):
        self.output=Path(output).resolve();self.quota=quota;self.np=np;self.plan=plan
        assert type(plan)is Plan and not plan.production_qualified
        assert set(expected_shapes)==FIELDS
        self.shapes={key:tuple(v)for key,v in expected_shapes.items()}
        assert quota.grant is None and KEY not in quota.holds
        assert self.output.is_relative_to(quota.output)and self.output.is_dir()
        self.pid=os.getpid();self.boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        self.remaining=plan.reservation;self.file_remaining={};self.file_caps={};self.active=None
        self.events=0;self.poisoned=False;self.receipts=[];self.emitted={};self.debited={};self.write_checks=0
        self.original_failed_path=self.output/'FAILED_NATIVE_STATE.npz';self.active_record=None
        self.file_caps[self.original_failed_path]=plan.npz_file_cap
        self.file_remaining[self.original_failed_path]=plan.npz_file_cap
        quota.hold(KEY,plan.reservation)

    def bind_active_record(self,provider):
        assert self.active_record is None and callable(provider)
        self.active_record=provider

    def charge(self,path,size):
        path=Path(path).absolute()
        original=(path==self.original_failed_path)
        if original:
            assert self.active_record is not None
            record=self.active_record();assert type(record)is dict and record.get('native_status')=='RETURNED','NO_ORIGINAL_FAILED_FILE_OUTSIDE_RETURNED_STEP'
        elif self.active is None or path not in self.active:
            return self.quota.charge_write(path,size)
        self._owner();assert type(size)is int and size>=0 and not path.is_symlink()
        assert path.parent.resolve()==self.output and not self.poisoned
        emitted=self.emitted.get(path,0)+size;needed=block(emitted)+BLOCK
        previous=self.debited.get(path,0);cost=needed-previous
        assert 0<=cost<=self.remaining and needed<=self.file_caps[path]and cost<=self.file_remaining[path]
        self.emitted[path]=emitted;self.debited[path]=needed;self.file_remaining[path]-=cost
        self.remaining-=cost;self.quota.holds[KEY]=self.remaining;self.write_checks+=1

    @contextmanager
    def protected(self,paths):
        self._owner();assert self.active is None and not self.poisoned
        selected={Path(p).absolute()for p in paths}
        assert selected and all(p.parent.resolve()==self.output and not p.is_symlink()for p in selected)
        assert not any(p in self.file_caps for p in selected),'NO_PROTECTED_PATH_REUSE'
        self.active=selected
        for p in selected:
            cap=block(self.plan.metadata_upper)+BLOCK if p.suffix=='.json'else self.plan.npz_file_cap
            self.file_caps[p]=cap;self.file_remaining[p]=cap
        try:yield
        except BaseException:self.poisoned=True;raise
        finally:self.active=None

    # emit below is byte-for-byte the original method except the metadata and
    # one-sticky-event bounds. Its encoder/NPZ/durability/readback remain exact.

    def emit(self,record):
        assert not self.poisoned and self.events<1 and self.active is None
        number=self.events;self.events+=1
        assert record['sticky_native_block_after_step_exception']is True
        states={}
        for stage in STATES:
            if stage not in record:continue
            arrays={k:self.np.asarray(v)for k,v in record[stage].items()}
            assert set(arrays)==FIELDS
            assert all(v.dtype==self.np.dtype('float64')and v.shape==self.shapes[k]and v.nbytes<=8192 for k,v in arrays.items())
            states[stage]=arrays
        metadata={k:v for k,v in record.items()if k not in STATES}
        metadata['available_state_names']=list(states)
        metadata['missing_state_names']=[k for k in STATES if k not in states]
        metadata['record_is_diagnostic_not_physical_continuation_authority']=True
        encoded=encode(metadata)
        raw=json.dumps(encoded,separators=(',',':'),allow_nan=False).encode()+b'\n'
        assert len(raw)<=self.plan.metadata_upper,'COMPLETE_EXCEPTION_METADATA_TOO_WIDE'
        targets={k:self.output/('EXCEPTION_'+str(number)+'_'+k+'.npz')for k in states}
        meta=self.output/('EXCEPTION_'+str(number)+'_RECORD.json')
        assert not any(p.exists()for p in [*targets.values(),meta])
        with self.protected([*targets.values(),meta]):
            for stage,path in targets.items():
                with path.open('xb')as stream:self.np.savez_compressed(stream,**states[stage]);stream.flush()
            with meta.open('xb')as stream:stream.write(raw);stream.flush()
            for stage,path in targets.items():
                with path.open('rb')as stream:os.fsync(stream.fileno())
                with self.np.load(path,allow_pickle=False)as saved:
                    assert set(saved.files)==FIELDS
                    for key in FIELDS:
                        assert saved[key].shape==states[stage][key].shape and saved[key].dtype==states[stage][key].dtype
                        assert saved[key].tobytes(order='C')==states[stage][key].tobytes(order='C')
            with meta.open('rb')as stream:os.fsync(stream.fileno())
            assert meta.read_bytes()==raw and encode(decode(json.loads(raw)))==encoded
            directory=os.open(self.output,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(directory)
            finally:os.close(directory)
        result=dict(complete_available_diagnostics=True,complete_original_failure_capture=False,
                    no_native_continuation_authorized=True,event=number,
                    native_status=record['native_status'],available_state_names=list(states),
                    missing_state_names=metadata['missing_state_names'],metadata_path=str(meta),
                    file_SHA256={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in [*targets.values(),meta]},
                    remaining_preheld_charge=self.remaining,
                    live_driver_Source_completecapacity_replay_auditor_qualified=False)
        self.receipts.append(result);return result
