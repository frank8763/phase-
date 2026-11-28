"""Fresh original32 source namespace. No inherited old task/window authority."""
import hashlib,importlib.util,json,os,stat,sys,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
SOURCE=R/'runs'/C.name;STUDY=SOURCE
METHOD=os.environ.get('PHASE_FILTER_METHOD','');assert METHOD in {'PSF','PCBF'}
RID=os.environ.get('PHASE_FORMAL_ASSIGNMENT','UNADMITTED')
assert RID and '/' not in RID and RID not in {'.','..'}
O=SOURCE/'assignments'/METHOD/RID
OLD=R/'experiments/v1281_partial_reconnection_fixed24'
PRODUCTION_QUALIFIED=False
ACTIVE_EXEC_GUARD=None

def safe_path(path):
    path=Path(path).absolute();assert path.is_relative_to(R)
    for p in [path,*path.parents]:
        if p==R.parent:break
        try:kind=p.lstat().st_mode
        except FileNotFoundError:continue
        assert not stat.S_ISLNK(kind),'SOURCE_OR_OUTPUT_SYMLINK_REFUSED'
    return path

def sha(p):return hashlib.sha256(safe_path(p).read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def metadata():
    module=sys.modules.get('V2252_exact_metadata')
    if module is None:module=load('V2252_exact_metadata',C/'metadata_pack.py')
    assert Path(module.__file__).resolve()==C/'metadata_pack.py'
    return module
def read(p):
    p=safe_path(p)
    raw=metadata().read_bytes(p) if p.is_file() and p.stat().st_size==0 and p.suffix=='.json' else p.read_bytes()
    return json.loads(raw)
def put(p,x):
    p=safe_path(p);raw=json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False,default=lambda a:a.tolist()).encode()+b'\n'
    assert p.is_relative_to(O) and len(raw)<=4194304
    temporary=p.with_suffix(p.suffix+'.tmp');safe_path(temporary).write_bytes(raw);temporary.replace(p)
def load(n,p):
    p=safe_path(p);assert p.is_file() and p.suffix=='.py'
    if ACTIVE_EXEC_GUARD is not None:ACTIVE_EXEC_GUARD.pinned(p)
    spec=importlib.util.spec_from_file_location(n,p);module=importlib.util.module_from_spec(spec);sys.modules[n]=module
    spec.loader.exec_module(module);return module

def remaining(w):
    assert w['boot_id']==Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    return min(w['absolute_deadline_unix']-time.time(),w['hard_stop_monotonic']-time.monotonic())

def admission(task):
    raise RuntimeError('V2271_COUPLED_FS_SOURCE_CAPACITY_MODEL_REPLAY_AUDIT_UNQUALIFIED')
def native_authority():
    raise RuntimeError('V2271_READONLY_NUMERICAL_PEER_NOT_QUALIFIED_OR_ADMITTED')
