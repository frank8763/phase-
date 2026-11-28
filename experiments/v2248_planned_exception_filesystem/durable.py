"""Production-shape durability join; no runtime/vehicle authority."""
import hashlib,os
from experiments.v2247_planned_exception_channel.channel import PlannedFailureSink,FIELDS
class DurableFailureSink(PlannedFailureSink):
    def emit(self,record):
        result=super().emit(record);path=self.original_failed_path
        if not path.exists():
            result['original_failed_npz_present']=False
            result['original_failed_npz_missing_not_fabricated']=True
            return result
        assert not path.is_symlink()and record['native_status']=='RETURNED'
        with path.open('rb')as f:os.fsync(f.fileno())
        with self.np.load(path,allow_pickle=False)as saved:
            assert set(saved.files)==FIELDS
            for key in FIELDS:
                value=self.np.asarray(record['after_state'][key])
                assert saved[key].shape==value.shape and saved[key].dtype==value.dtype
                assert saved[key].tobytes(order='C')==value.tobytes(order='C')
        fd=os.open(self.output,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        result['original_failed_npz_present']=True
        result['original_failed_npz_all_bits_readback']=True
        result['file_SHA256'][str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
        return result
