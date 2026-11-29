"""One real import/configuration/cache join. Never vehicle authority."""
import fcntl,hashlib,importlib.util,json,os,sys,time,traceback,types
from pathlib import Path
R=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(R))
S=R/'runs/v2309_actual_runtime_bootstrap'
BASE=R/'experiments/v2271_joined_initializer_recording_driver'
K='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
 assert os.sched_getaffinity(0)=={2}
 locks=[]
 for n in ('runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock'):
  f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(f)
 assert sha((R/'REVIEW_PENDING').read_bytes())==K
 p=S/'CANDIDATE.json';raw=p.read_bytes();c=json.loads(raw)
 assert c['scope']=='V2309_NONMODEL_RUNTIME_JOIN'and time.time()<c['deadline_unix']
 assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==c['boot_id']
 once=S/'BOOTSTRAP_ONCE.json'
 with once.open('xb')as f:
  f.write(json.dumps(dict(candidate_sha256=sha(raw),pid=os.getpid(),startticks=Path('/proc/self/stat').read_text().split(') ',1)[1].split()[19],boot_id=c['boot_id'],attempts=1)).encode());f.flush();os.fsync(f.fileno())
 source=dict(c['inherited_files'],**c['files']) if 'inherited_files'in c else None
 if source is None:
  from experiments.v2302_integrated_psf_capability.capacity import inherit
  q=R/c['inherit_freeze_path'];b=q.read_bytes();assert sha(b)==c['inherit_freeze_sha256']
  source=dict(inherit(q,json.loads(b))['files'],**c['files'])
 opened=[];blocked=[];executed=[];loaded={}
 start=time.monotonic();result=dict(scope=c['scope'],passed=False,whole_runtime_qualified=False,models_authorized=False,Source_qualification=False,models=0,native=0,replay=0,scientific_audit=0,optimizer_queries=0,formal48=0)
 def no_model_files(event,args):
  if event=='open'and args and isinstance(args[0],(str,bytes)):
   name=os.fsdecode(args[0])
   if name.endswith('.mjb')or name==str(R/'current/runner.py'):
    opened.append(name);raise RuntimeError('BOOTSTRAP_MODEL_RUNNER_FILE_FORBIDDEN')
 sys.addaudithook(no_model_files)
 try:
  sys.path[:0]=[str(BASE),str(R),str(R/'runs/v1491_priest_dependency_target/site')]
  import mujoco as mj
  def deny(*a,**k):
   blocked.append('ORIGINAL_MODEL_OR_SCIENTIFIC_CALL')
   raise RuntimeError('V2309_NO_MODEL_OR_SCIENTIFIC_AUTHORITY')
  # Replace constructors before ANY project runtime/actor/predictor import.
  class NoModel:
   def __new__(cls,*a,**k):return deny()
   from_binary_path=from_xml_path=from_xml_string=staticmethod(deny)
  for n in ('MjModel','MjData','Renderer'):setattr(mj,n,NoModel)
  for n in ('mj_step','mj_step1','mj_step2','mj_forward','mj_inverse','mj_kinematics','mj_collision','mj_setState'):
   setattr(mj,n,deny)
  callbacks={n:getattr(mj,n)()is None for n in ('get_mjcb_control','get_mjcb_passive','get_mjcb_sensor','get_mjcb_act_dyn','get_mjcb_act_gain','get_mjcb_act_bias')}
  assert all(callbacks.values())
  # Parent checker is used for code verification only, NEVER install/admission.
  spec=importlib.util.spec_from_file_location('V2309_checker',BASE/'exec_guard.py')
  m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
  checker=m.ExecGuard(R,source,c['recipes'])
  def pinned(path):
   p=Path(path).absolute();assert p.is_relative_to(R)and '..'not in p.parts
   for q in(p,*p.parents):
    if q==R.parent:break
    if q.is_symlink():
     row=c['aliases'][str(q.relative_to(R))]
     assert os.readlink(q)==row['link']and q.resolve()==R/row['target']and sha(q.resolve().read_bytes())==row['sha256']
   b=p.read_bytes();assert source[str(p.relative_to(R))]==sha(b)
   return p,b
  checker.pinned=pinned
  def audit(event,args):
   if event=='exec':
    code=args[0];name=code.co_filename
    if name.startswith(str(R)+'/'):
     receipt=checker.check_code(code);executed.append(receipt)
   if event=='subprocess.Popen':
    executable=args[0]
    assert Path(executable).name in ('du','ionice'),'NO_COMPILER_OR_NEW_WORKER'
  sys.addaudithook(audit)
  def profile(frame,event,arg):
   if event=='call'and frame.f_code.co_filename.startswith(str(R)+'/'):
    name=frame.f_code.co_name;obj=frame.f_locals.get('self')
    if name in {'create_vehicle','initialize','replay','audit','predict','expand','search','minimize'}or(name=='__init__'and obj is not None and any(x in type(obj).__name__ for x in ('Predictor','Expander','Allocator','Reserve','Vehicle','Actor','Renderer'))):deny()
  sys.setprofile(profile)
  def load(name,path):
   p,_=pinned(path);spec=importlib.util.spec_from_file_location(name,p)
   module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module);loaded[name]=str(p.relative_to(R));return module
  context=types.ModuleType('context');context.__file__=str(Path(__file__))
  def remaining(w):return min(w['absolute_deadline_unix']-time.time(),w['hard_stop_monotonic']-time.monotonic())
  window=dict(normal_end_unix=c['deadline_unix']-30,absolute_deadline_unix=c['deadline_unix'],hard_stop_monotonic=time.monotonic()+c['deadline_unix']-time.time(),boot_id=c['boot_id'])
  context.__dict__.update(SOURCE=S,C=BASE,O=S,R=R,OLD=R/'experiments/v1281_partial_reconnection_fixed24',METHOD='PSF',ACTIVE_EXEC_GUARD=None,load=load,read=lambda p:json.loads(p.read_bytes()),sha=lambda p:sha(p.read_bytes()),remaining=remaining,put=deny,admission=deny)
  assert 'context'not in sys.modules;sys.modules['context']=context
  runtime=load('V2309_actual_runtime_join',BASE/'runtime_binding.py')
  binding=runtime.bind(S/'actual',window,'full',prepared_sources=source)
  import kernel,planner,fast_predict,brake_reserve
  # Observe actual aliases and exact real cache receipts, no DLL function called.
  assert kernel.O==planner.O==S/'actual'
  assert planner.library is brake_reserve.library
  assert binding['cached_library_binding']['FFI_loads']==binding['cached_library_binding']['FFI_calls']==0
  result.update(passed=True,actual_runtime_bind_returned=True,cache=binding['cached_library_binding'],callbacks_all_none=callbacks,source_checked_execs=executed,loaded_by_exact_context=loaded,actual_alias_origins={n:dict(path=getattr(sys.modules[n],'__file__',None))for n in ('kernel','planner','fast_predict','brake_reserve')},original_guard_installed=False,whole_runtime_qualified=False,model_authority=False)
 except BaseException as e:
  result.update(first_error=dict(type=type(e).__name__,repr=repr(e),traceback=traceback.format_exc()),actual_runtime_bind_returned=False,source_checked_execs=executed,loaded_by_exact_context=loaded)
 finally:
  sys.setprofile(None)
  result.update(model_file_opens=opened,forbidden_call_attempts=blocked,wall_s=time.monotonic()-start,closed=True)
  b=(json.dumps(result,separators=(',',':'),allow_nan=False)+'\n').encode()
  assert len(b)<=32768,'COMPLETE_BOOTSTRAP_REPORT_CAP'
  with(S/'RESULT.json').open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
  print(json.dumps({k:result.get(k)for k in ('passed','first_error','actual_runtime_bind_returned','models','native','formal48')}),flush=True)
  for f in reversed(locks):f.close()
 return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
