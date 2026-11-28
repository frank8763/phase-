"""Independent bounded ZIP/NPY bytes, no NumPy or producer decoder dependency."""
import ast,hashlib,math,os,stat,zipfile
from contextlib import contextmanager
from pathlib import Path
FIELDS=dict(qpos=(20,),qvel=(19,),ctrl=(11,),mocap_pos=(1,3),mocap_quat=(1,4),time=())
R=Path(__file__).resolve().parents[2]
sha=lambda x:hashlib.sha256(x).hexdigest()

def identity(p):
    p=Path(p).absolute();assert p.is_relative_to(R/'runs')and '..'not in p.parts
    assert all(not q.is_symlink()for q in [p,*p.parents]if q.is_relative_to(R))
    s=p.lstat();assert stat.S_ISREG(s.st_mode)
    return dict(path=str(p.relative_to(R)),bytes=s.st_size,allocated=s.st_blocks*512,mtime_ns=s.st_mtime_ns,device=s.st_dev,inode=s.st_ino,nlink=s.st_nlink)

def file_digest(p):
    before=identity(p);h=hashlib.sha256()
    with open(p,'rb')as f:
        assert (os.fstat(f.fileno()).st_dev,os.fstat(f.fileno()).st_ino)==(before['device'],before['inode'])
        while True:
            b=f.read(65536)
            if not b:break
            h.update(b)
    assert identity(p)==before
    return dict(**before,sha256=h.hexdigest())

def exact(f,n):
    b=f.read(n);assert len(b)==n,'NPY_TRUNCATED_PAYLOAD';return b

@contextmanager
def payload(z,key,shape):
    info=z.getinfo(key+'.npy');assert info.file_size<=134217728 and info.compress_size<=134217728
    assert not info.flag_bits&1 and info.compress_type in {zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED}
    with z.open(info)as f:
        magic=exact(f,8);assert magic[:6]==b'\x93NUMPY'and magic[6:]in {b'\x01\x00',b'\x02\x00'}
        n=int.from_bytes(exact(f,2 if magic[6]==1 else 4),'little');assert 0<n<=16384
        raw=exact(f,n);assert raw.endswith(b'\n');header=ast.literal_eval(raw.decode('latin1'))
        assert type(header)is dict and set(header)=={'descr','fortran_order','shape'}
        assert header['descr']=='<f8'and header['fortran_order']is False
        assert type(header['shape'])is tuple and all(type(v)is int and v>=0 for v in header['shape'])
        assert header['shape']==shape,'NPY_SHAPE_MISMATCH'
        size=8*math.prod(shape);assert f.tell()+size==info.file_size,'NPY_SIZE_HEADER_MISMATCH'
        yield f,size
        assert f.read(1)==b'','NPY_UNCONSUMED_OR_TRAILING_PAYLOAD'

def members(z,expected):
    names=z.namelist();assert len(names)==len(set(names))and set(names)=={n+'.npy'for n in expected}
    assert sum(i.file_size for i in z.infolist())<=134217728

def compare_bytes(a,b):
    assert a==b,'FULL_STATE_BIT_MISMATCH'
