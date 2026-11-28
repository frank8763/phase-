"""Retain original NPZ bytes unchanged; failed canonical rows stay missing."""
import ast
import hashlib
import io
import math
import struct
import zipfile

KEYS={'qpos','qvel','ctrl','mocap_pos','mocap_quat','time'}

def describe(raw):
    assert type(raw)is bytes and 0<len(raw)<=65536,'FAILED_STATE_BYTE_LIMIT'
    shapes={};when=None
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        assert len(z.infolist())==6 and {i.filename for i in z.infolist()}=={k+'.npy'for k in KEYS},'ORIGINAL_FAILED_STATE_FIELDS'
        for item in z.infolist():
            assert item.file_size<=8192 and not item.is_dir(),'NPY_SIZE'
            b=z.read(item);assert b[:6]==b'\x93NUMPY'and tuple(b[6:8])in((1,0),(2,0)),'NPY_HEADER'
            width=2 if b[6:8]==b'\x01\x00'else 4
            length=struct.unpack('<H'if width==2 else'<I',b[8:8+width])[0];assert length<=4096
            h=ast.literal_eval(b[8+width:8+width+length].decode('latin1'))
            assert h['descr']=='<f8'and h['fortran_order']is False,'ORIGINAL_NUMERIC_DTYPE'
            shape=h['shape'];assert type(shape)is tuple and all(type(n)is int and n>=0 for n in shape)
            payload=b[8+width+length:];assert len(payload)==8*math.prod(shape)
            shapes[item.filename[:-4]]=list(shape)
            if item.filename=='time.npy':
                assert shape==();when=struct.unpack('<d',payload)[0]
    # No float conversion of qpos/qvel/ctrl/mocap. Preserve any nonfinite bits.
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),shapes=shapes,time=when)

class OriginalFailureRetention:
    def __init__(self,*,episode_id,expected_shapes,write_bytes):
        assert type(episode_id)is str and episode_id and set(expected_shapes)==KEYS
        self.episode=episode_id;self.shapes=expected_shapes;self.write=write_bytes
        self.events=[];self.poisoned=False

    def retain(self,raw,*,phase,before_native,after_native,native_status):
        assert not self.poisoned,'POISONED_RETENTION'
        self.poisoned=True
        assert phase in ('normal','error_stop')and len(self.events)<2,'FAILURE_PHASE_OR_COUNT'
        assert not self.events or self.events[-1]['phase']=='normal'and phase=='error_stop','FAILURE_ORDER_NO_RETRY'
        assert native_status=='RETURNED','UNKNOWN_NATIVE_NO_CONTINUATION'
        assert type(before_native)is int and type(after_native)is int and 0<=before_native<60000 and after_native==before_native+1,'NATIVE_ATTEMPT_COUNT'
        if self.events:
            assert self.events[-1]['after_native']<=before_native<self.events[-1]['after_native']+200,'OUTSIDE_SINGLE_ERRORSTOP'
        info=describe(raw);assert info['shapes']==self.shapes,'FAILURE_MODEL_SHAPES'
        assert math.isfinite(info['time'])and abs(info['time']-.01*after_native)<=1e-8,'SNAPSHOT_NATIVE_CLOCK'
        name='ORIGINAL_FAILED_'+phase.upper()+'_'+str(after_native).zfill(6)+'.npz'
        # Caller supplies quota-managed exclusive writer; no hidden path writes.
        self.write(name,raw)
        value=dict(episode_id=self.episode,phase=phase,before_native=before_native,after_native=after_native,
                   original_npz_retained_as=name,bytes=info['bytes'],sha256=info['sha256'],
                   canonical_missing_row_not_fabricated=True,complete_replay_or_physical_audit_qualified=False)
        self.events.append(value);self.poisoned=False
        return value
