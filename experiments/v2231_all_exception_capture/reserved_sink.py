"""Pre-held exception-only quota channel; original NPZ field schema retained.

Driver, complete filesystem lifecycle, worst-case widths and library identity
still need qualification. This module does not issue runtime/Source authority.
"""
from contextlib import contextmanager
import hashlib,json,os
from pathlib import Path

KEY='all-original-step-exceptions'
BLOCK=4096
PER_FILE=256*1024
TOTAL=8*PER_FILE
FIELDS={'time','qpos','qvel','ctrl','mocap_pos','mocap_quat'}

def block(n):return(n+BLOCK-1)//BLOCK*BLOCK

class ReservedFailureSink:
    def __init__(self,quota,*,output,np,expected_shapes):
        self.output=Path(output).resolve();self.quota=quota;self.np=np
        assert set(expected_shapes)==FIELDS
        self.shapes={key:tuple(value)for key,value in expected_shapes.items()}
        assert quota.grant is None and KEY not in quota.holds,'RESERVE_BEFORE_NORMAL_GRANT'
        assert self.output.is_relative_to(quota.output)and self.output.is_dir()
        self.pid=os.getpid();self.boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        self.remaining=TOTAL;self.file_remaining={};self.active=None;self.events=0
        self.poisoned=False;self.receipts=[]
        # Actual production quota performs original all-runs/task/hold checks.
        # A fixture object used in a unit test is not a production reservation.
        quota.hold(KEY,TOTAL)

    def _owner(self):
        assert os.getpid()==self.pid and Path('/proc/sys/kernel/random/boot_id').read_text().strip()==self.boot
        assert self.quota.holds[KEY]==self.remaining,'RESERVATION_IDENTITY_CHANGED'

    def charge(self,path,size):
        """Bind as the real OutputBoundary reserve callback before native use."""
        path=Path(path).absolute()
        if self.active is None or path not in self.active:
            return self.quota.charge_write(path,size)
        self._owner()
        assert type(size)is int and size>=0 and not path.is_symlink()
        assert path.parent.resolve()==self.output and not self.poisoned
        # Opening and every write are separately charged, including repeated
        # ZIP headers/seeks. No compression/replacement credit is returned.
        cost=block(size)+BLOCK
        assert cost<=self.remaining and cost<=self.file_remaining[path],'EXCEPTION_RESERVED_BYTES_EXHAUSTED'
        self.remaining-=cost;self.file_remaining[path]-=cost
        # Monotonically consume the pre-existing unwritten hold. Single writer
        # only: no grant refresh, expiry extension or new capacity is created.
        self.quota.holds[KEY]=self.remaining

    @contextmanager
    def protected(self,paths):
        self._owner();assert self.active is None and not self.poisoned
        selected={Path(p).absolute()for p in paths}
        assert selected and all(p.parent.resolve()==self.output and not p.is_symlink()for p in selected)
        assert not any(p in self.file_remaining for p in selected),'NO_PROTECTED_PATH_REUSE'
        self.active=selected
        for p in selected:self.file_remaining[p]=PER_FILE
        try:yield
        except BaseException:
            self.poisoned=True
            raise
        finally:self.active=None

    def __call__(self,record):
        assert not self.poisoned and self.events<2 and self.active is None
        number=self.events;self.events+=1
        stage_names=['before_state','after_state']
        if record['native_status']=='RETURNED':stage_names.insert(1,'immediate_native_state')
        states={}
        for stage in stage_names:
            value=record[stage];assert set(value)==FIELDS
            arrays={key:self.np.asarray(value[key])for key in FIELDS}
            assert all(v.dtype==self.np.dtype('float64')and v.shape==self.shapes[key]for key,v in arrays.items())
            assert all(v.nbytes<=8192 for v in arrays.values()),'DECLARED_STATE_WIDTH_EXCEEDED'
            states[stage]=arrays
        # Full original state bits remain in NPZ, including nonfinite values.
        # A nonfinite contact/metadata value fails before writes: no lossy JSON.
        metadata={key:value for key,value in record.items()if key not in ('before_state','immediate_native_state','after_state')}
        raw=json.dumps(metadata,separators=(',',':'),allow_nan=False).encode()+b'\n'
        assert len(raw)<=192*1024,'FULL_EXCEPTION_CONTACT_METADATA_TOO_WIDE'
        targets={stage:self.output/('EXCEPTION_'+str(number)+'_'+stage+'.npz')for stage in stage_names}
        meta=self.output/('EXCEPTION_'+str(number)+'_RECORD.json')
        assert not any(p.exists()for p in [*targets.values(),meta])
        with self.protected([*targets.values(),meta]):
            for stage,path in targets.items():
                # Same six-field original compressed NPZ encoder. This does
                # not alter normal capture or introduce a replacement codec.
                with path.open('xb')as stream:
                    self.np.savez_compressed(stream,**states[stage]);stream.flush()
            with meta.open('xb')as stream:stream.write(raw);stream.flush()
            # A read-only descriptor exposes no unmetered write channel.
            # Actual filesystem durability still requires an independent IO
            # qualification; no such result is inferred from these calls.
            for stage,path in targets.items():
                with path.open('rb')as stream:os.fsync(stream.fileno())
                with self.np.load(path,allow_pickle=False)as saved:
                    assert set(saved.files)==FIELDS
                    for key in FIELDS:
                        assert saved[key].shape==states[stage][key].shape
                        assert saved[key].dtype==states[stage][key].dtype
                        assert saved[key].tobytes(order='C')==states[stage][key].tobytes(order='C')
            with meta.open('rb')as stream:os.fsync(stream.fileno())
            assert meta.read_bytes()==raw
            directory=os.open(self.output,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(directory)
            finally:os.close(directory)
        receipt=dict(complete_original_failure_capture=True,event=number,
                     native_status=record['native_status'],state_paths={k:str(v)for k,v in targets.items()},
                     metadata_path=str(meta),remaining_preheld_charge=self.remaining,
                     file_SHA256={str(path):hashlib.sha256(path.read_bytes()).hexdigest()for path in [*targets.values(),meta]},
                     production_writer_driver_source_replay_audit_qualified=False)
        self.receipts.append(receipt);return receipt

    def summary(self):
        return dict(events=self.events,remaining_preheld=self.remaining,poisoned=self.poisoned,
                    expired_normal_grant_not_modified=True,
                    native_Source_IO_capacity_driver_replay_audit_qualified=False)
