"""Fixed constant-array preflight only, in the original read-only namespace."""
import ast,copy,ctypes,fcntl,gzip,hashlib,heapq,importlib.util,inspect,itertools,json,math
import os,platform,selectors,shutil,signal,struct,subprocess,sys,tarfile,tempfile,time,traceback,zipfile
from pathlib import Path

R=Path(__file__).resolve().parents[2]
assert os.sched_getaffinity(0)=={0}and os.environ.get('PHASE_REPO')==str(R)
assert all(os.environ.get(k)=='1'for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'])
assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
assert not any(n in sys.modules for n in ['numpy','mujoco','torch','kernel','runtime','bindings'])
start=time.monotonic()
import numpy as np

array=np.asarray([[.9,.1],[-.2,.8]],dtype=np.float64)
eigen=np.linalg.eigvals(array)
assert np.isfinite(eigen).all()and np.array_equal(np.arange(4,dtype=np.float64),[0.,1.,2.,3.])
assert np.array_equal(np.linalg.solve(np.eye(2),np.ones(2)),np.ones(2))

def sha(path):
    h=hashlib.sha256()
    with path.open('rb')as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()

files={};module_paths={};unavailable=[]
for name,module in tuple(sys.modules.items()):
    filename=vars(module).get('__file__')if hasattr(module,'__dict__')else None
    if not filename:continue
    path=Path(filename)
    if not path.is_absolute():path=path.absolute()
    path=path.resolve()
    if not path.is_file():unavailable.append(dict(module=name,path=str(path)));continue
    module_paths[name]=str(path)
    if str(path)not in files:files[str(path)]=dict(bytes=path.stat().st_size,sha256=sha(path),kind='loaded_module_file')
elf_paths=set()
for line in Path('/proc/self/maps').read_text().splitlines():
    fields=line.split(None,5)
    if len(fields)<6 or not fields[5].startswith('/'):continue
    assert not fields[5].endswith(' (deleted)'),'DELETED_RUNTIME_MAPPING'
    path=Path(fields[5]).resolve()
    if not path.is_file():continue
    with path.open('rb')as f:magic=f.read(4)
    if magic==b'\x7fELF':elf_paths.add(str(path))
for filename in sorted(elf_paths):
    path=Path(filename)
    if filename not in files:files[filename]=dict(bytes=path.stat().st_size,sha256=sha(path),kind='mapped_ELF')
    else:files[filename]['mapped_ELF']=True
interpreter=Path(sys.executable).resolve();assert str(interpreter)in elf_paths
assert not unavailable
assert not any(n in sys.modules for n in ['mujoco','torch','kernel','runtime','bindings'])
for name,path in module_paths.items():
    if Path(path).is_relative_to(R):
        assert Path(path)==Path(__file__).resolve(),'UNEXPECTED_ORIGINAL_MODULE:'+name
report=dict(scope='READONLY_PHASE_NAMESPACE_FIXED_NUMPY_ENVIRONMENT_SNAPSHOT_NOT_ORIGINAL_BINDING',
    passed=True,python_executable=sys.executable,python_realpath=str(interpreter),Python=sys.version,
    numpy_version=np.__version__,CPU_affinity=sorted(os.sched_getaffinity(0)),nice=os.getpriority(os.PRIO_PROCESS,0),
    boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),namespace_pid=os.getpid(),
    installed_files=files,module_file_paths=module_paths,mapped_ELF_paths=sorted(elf_paths),
    constant_array_checks=3,loaded_native_initialization_and_internal_work_unknown=True,
    exact_original_modules_Predictor_Allocator_geometry_FFI_Source_physics_replay_audit=0,
    original_controller_query_or_formal_new8=0,actual_dependency_closure_qualified=False,
    external_library_bytes_archived_or_remote_recovered=False,
    reproducibility_limit='Installed library identity snapshot only; actual future runtime must reverify or refuse foreign mappings. No portable environment backup claim.',
    wall_s=time.monotonic()-start)
raw=json.dumps(report,sort_keys=True,separators=(',',':')).encode()+b'\n'
assert len(raw)<=98304
sys.stdout.buffer.write(raw)
