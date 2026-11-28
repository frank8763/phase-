"""Original normal serializers and Nplus1 under ONE quiescent held spend."""
import hashlib,json,os
from pathlib import Path
from context import R,load
from experiments.v2255_combined_prefix_reservation.combined import KEY
from close_debit import QuiescentCloseDebit

class CoupledCapture:
    def __init__(self,quota,np,initial,controller,*,deadline):
        self.quota=quota;self.np=np;self.initial=initial;self.controller=controller
        self.rows=self.contacts=self.commands=self.sensors=self.raw=self.encoded=0
        self.secondary_close_errors=[];self.finish_attempted=False;self.canonical_complete=False
        self.receipts=[];self.close_deadline=deadline;self.close_policy=None
        self.original=load('V2257_unchanged_normal_text_IO',R/'experiments/v2252_original32_filter_assembly/capture.py')
    def update(self,vehicle,*,requested_native=0):
        np=self.np
        assert len(vehicle.rows)>=self.rows and len(vehicle.contacts)>=self.contacts and len(vehicle.commands)>=self.commands and len(vehicle.sensor_rows)>=self.sensors
        for row in vehicle.rows[self.rows:]:self.raw+=sum(np.asarray(value).nbytes for value in row.values())
        for sequence,start in [(vehicle.contacts,self.contacts),(vehicle.commands,self.commands),(vehicle.sensor_rows,self.sensors)]:
            for item in sequence[start:]:self.encoded+=len(json.dumps(item,separators=(',',':'),allow_nan=False,default=lambda x:x.tolist()).encode())+16
        self.rows=len(vehicle.rows);self.contacts=len(vehicle.contacts);self.commands=len(vehicle.commands);self.sensors=len(vehicle.sensor_rows)
        # Same original byte accounting, but the combined controller already
        # holds actual prefix + prospective closure; never replace that hold.
        return 2*(self.raw+self.encoded)+262144
    def _durable(self,path):
        path=Path(path);before=path.lstat();assert not path.is_symlink() and path.is_file()
        with path.open('rb')as f:
            os.fsync(f.fileno());digest=hashlib.sha256()
            for block in iter(lambda:f.read(65536),b''):digest.update(block)
            after=os.fstat(f.fileno())
        assert(before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
        self.receipts.append(dict(path=str(path),bytes=after.st_size,sha256=digest.hexdigest()))
    def _bits(self,path,arrays):
        np=self.np
        with np.load(path,allow_pickle=False)as saved:
            assert set(saved.files)==set(arrays)
            for key,expected in arrays.items():
                a=np.asarray(expected);b=saved[key]
                assert a.shape==b.shape and a.dtype==b.dtype and a.tobytes()==b.tobytes(),'COUPLED_FULL_ARRAY_BITS:'+key
    def finish_all(self,vehicle):
        assert not self.finish_attempted;self.finish_attempted=True
        assert self.controller.mode=='sealed' and self.quota.grant is None
        if not self.controller.canonical_gap:self.update(vehicle)
        np=self.np;physical={}
        def capture():
            with self.original.exact_compressed_paths(vehicle.out,self.secondary_close_errors):physical.update(vehicle.finish())
            if vehicle.rows:
                expected={key:np.asarray([row[key]for row in vehicle.rows])for key in vehicle.rows[0]}
                self._bits(vehicle.out/'NATIVE_TRACE.npz',expected)
                self._durable(vehicle.out/'NATIVE_TRACE.npz')
            for name in ['BODY_COMMANDS.json','CONTACTS.json.gz','SENSORS.json.gz']:self._durable(vehicle.out/name)
            self._directories(vehicle)
        def Nplus1():
            assert len(vehicle.rows)==vehicle.count and not self.controller.canonical_gap
            arrays={key:np.concatenate([self.initial[key][None],np.asarray([row[key]for row in vehicle.rows]) if vehicle.rows else np.empty((0,)+self.initial[key].shape,dtype=self.initial[key].dtype)],axis=0)for key in self.initial}
            path=vehicle.out.parent/'FULL_STATE_NPLUS1.npz'
            self.quota.save_npz(path,arrays,np);self._bits(path,arrays);self._durable(path)
            self._directories(vehicle)
            self.canonical_complete=True
        self.close_policy=QuiescentCloseDebit(self.quota,self.controller,vehicle,self.initial,np,deadline=self.close_deadline)
        with self.close_policy:
            if self.controller.canonical_gap:
                # Preserve ALL available old normal prefix even when a returned or
                # UNKNOWN failed step leaves a canonical count gap. Never invent
                # the missing Nplus1 frame or run original replay on this branch.
                with self.quota.spend(KEY):
                    capture();self._directories(vehicle)
                self.controller.capture_saved=True
                self.quota.release(KEY);self.controller.closed=True;self.controller.mode='saved_available_prefix'
                physical['canonical_Nplus1_omitted_due_gap_or_unknown']=True
            else:self.controller.save_all(capture,Nplus1)
        physical['coupled_recording']=dict(canonical_complete=self.canonical_complete,receipts=self.receipts,controller=self.controller.summary(),actual_physical_qualification=False)
        return physical

    def _directories(self,vehicle):
        for directory in {vehicle.out,vehicle.out.parent}:
            fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
