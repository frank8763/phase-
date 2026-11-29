"""One real metadata dispatch reproduction. No scientific entry or numeric imports."""
import fcntl,hashlib,importlib.abc,importlib.util,json,os,sys,time,types
from pathlib import Path
R=Path(__file__).resolve().parents[2];D=Path(__file__).resolve().parent
S=R/'runs/v2313_context_dispatch_repair';BASE=R/'experiments/v2271_joined_initializer_recording_driver'
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
 assert os.sched_getaffinity(0)=={5}
 h=json.loads((R/'runs/v2152_weekend_research_program/LATEST_HANDOFF.md').read_text().split('V2313_BOOTSTRAP ',1)[1]);assert time.time()<h['deadline_unix']
 locks=[]
 for n in ('runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock'):
  f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(f)
 assert sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 with(S/'CHECK_ONCE.json').open('xb')as f:
  f.write(json.dumps(dict(scope=h['scope'],pid=os.getpid(),boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),startticks=Path('/proc/self/stat').read_text().split(') ',1)[1].split()[19],software_only=True)).encode());f.flush();os.fsync(f.fileno())
 class Deny(importlib.abc.MetaPathFinder):
  def find_spec(self,fullname,path=None,target=None):
   if fullname.split('.')[0]in {'numpy','mujoco','scipy','torch','jax'}:raise RuntimeError('NO_NUMERICAL_IMPORT:'+fullname)
 sys.meta_path.insert(0,Deny())
 def event(name,args):
  if name in {'subprocess.Popen','ctypes.dlopen'}:raise RuntimeError('NO_SUBPROCESS_OR_FFI')
  if name=='open'and args and isinstance(args[0],(str,bytes))and os.fsdecode(args[0]).endswith('.mjb'):raise RuntimeError('NO_MODEL_OPEN')
 sys.addaudithook(event)
 def profile(frame,event,arg):
  if event=='call'and frame.f_code.co_filename.startswith(str(R)+'/')and frame.f_code.co_name in {'bind','install','initialize','create_vehicle','audit','replay','predict','search','run','main'}:raise RuntimeError('NO_SCIENTIFIC_BODY')
 sys.setprofile(profile)
 os.environ['PHASE_FILTER_METHOD']='PSF';sys.path[:0]=[str(BASE),str(R),str(D)]
 original=R/'experiments/v2302_integrated_psf_capability/context.py';raw=original.read_bytes()
 expected=json.loads((R/'CURRENT_EXPERIMENT.json').read_bytes())['V2313_context_dispatch_repair']['original_context_sha256']
 def context(source):
  m=types.ModuleType('context');m.__file__=str(original);sys.modules['context']=m
  exec(compile(source,str(original),'exec',dont_inherit=True),vars(m));return m
 before=context(raw)
 try:before.load('V2313_baseline_runtime',BASE/'runtime_binding.py')
 except ImportError as err:
  assert 'derived_auditor'in str(err);first=dict(type=type(err).__name__,message=str(err))
 else:raise AssertionError('EXPECTED_REAL_BASELINE_DISPATCH_FAILURE')
 import transform
 fixed=transform.source(raw,expected)
 after=context(fixed)
 runtime=after.load('V2313_corrected_runtime_definitions',BASE/'runtime_binding.py')
 assert callable(runtime.bind)and runtime.R==R
 bodies={}
 for name in ('driver.py','navigation.py','audit_component.py'):
  b=after.derived(BASE/name);assert type(b)is bytes
  compile(b,str(BASE/name),'exec',dont_inherit=True);bodies[name]=dict(bytes=len(b),sha256=sha(b))
 assert after.derived(BASE/'runtime_binding.py')is None
 try:transform.source(raw+b'\n',expected)
 except ValueError as err:assert str(err)=='CONTEXT_TRANSFORM_PREIMAGE_SHA'
 else:raise AssertionError('CHANGED_SOURCE_ACCEPTED')
 assert original.read_bytes()==raw and not(R/'runs/v2302_integrated_psf_capability').exists()
 assert not any(n in sys.modules for n in ('numpy','mujoco','scipy','torch','jax'))
 sys.setprofile(None)
 result=dict(scope=h['scope'],software_dispatch_reproduction_complete=True,baseline_first_error=first,
 actual_corrected_context_load_runtime_definitions=True,actual_derived_source_compile=bodies,
 wrong_preimage_refused=True,AST_only_import_origin_changed=True,
 original_context_path=str(original.relative_to(R)),original_context_sha256=sha(raw),future_context_sha256=sha(fixed),
 original_context_and_frozen_candidates_unchanged=True,future_transform_not_installed_in_production=True,
 runtime_bind_called=False,full_runtime_qualification=False,scientific_authority=False,models_authorized=False,
 original_model_native_optimizer_replay_scientific_audit=0,formal48=0)
 b=(json.dumps(result,separators=(',',':'))+'\n').encode();assert len(b)<=4096
 with(S/'RESULT.json').open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 print(json.dumps(result,separators=(',',':')),flush=True)
if __name__=='__main__':main()
