"""Actual available-state NPZ and lossless exceptional-contact metadata writer."""
import hashlib,json,os
from experiments.v2232_reserved_writer_filesystem.cumulative_sink import CumulativeFailureSink
from experiments.v2231_all_exception_capture.reserved_sink import FIELDS
from experiments.v2233_raw_contact_diagnostics.metadata_bits import encode,decode

STATES=('before_state','immediate_native_state','after_state')

class ContactDiagnosticSink(CumulativeFailureSink):
    def __call__(self,record):
        try:return self.emit(record)
        except BaseException:
            self.poisoned=True
            raise

    def emit(self,record):
        assert not self.poisoned and self.events<2 and self.active is None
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
        assert len(raw)<=192*1024,'COMPLETE_EXCEPTION_METADATA_TOO_WIDE'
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
