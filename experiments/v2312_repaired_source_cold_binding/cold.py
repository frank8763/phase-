"""First full repaired-source cold binding; every model/solve remains forbidden."""
import fcntl,hashlib,importlib.util,json,os,sys,time,traceback,types
from pathlib import Path
R=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(R))
S=R/'runs/v2312_repaired_source_cold_binding'
BASE=R/'experiments/v2271_joined_initializer_recording_driver'
D=R/'experiments/v2302_integrated_psf_capability'
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
 assert os.sched_getaffinity(0)=={2}
 locks=[]
 for n in ('runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock'):
  f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(f)
 assert sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 raw=(S/'CANDIDATE.json').read_bytes();c=json.loads(raw)
 assert c['scope']=='V2312_COMPLETE_REPAIRED_SOURCE_NONMODEL_BINDING'and time.time()<c['deadline_unix']
 assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==c['boot_id']
 with(S/'COLD_ONCE.json').open('xb')as f:
  f.write(json.dumps(dict(candidate_sha256=sha(raw),attempts=1,pid=os.getpid(),startticks=Path('/proc/self/stat').read_text().split(') ',1)[1].split()[19],boot_id=c['boot_id'])).encode());f.flush();os.fsync(f.fileno())
 from experiments.v2302_integrated_psf_capability.capacity import inherit
 p=R/c['inherit_freeze_path'];parent=p.read_bytes();assert sha(parent)==c['inherit_freeze_sha256']
 files=dict(inherit(p,json.loads(parent))['files'],**c['files'])
 receipts=[];denials=[];start=time.monotonic()
 result=dict(scope=c['scope'],passed=False,models_authorized=False,full_vehicle_Source_qualified=False,models=0,native=0,optimizer_queries=0,replay=0,scientific_audit=0,formal48=0)
 def deny(*a,**k):
  denials.append('SCIENTIFIC_BODY_OR_MODEL_FORBIDDEN');raise RuntimeError('COLD_SOURCE_NO_MODEL_OR_SOLVE')
 def open_guard(event,args):
  if event=='open'and args and isinstance(args[0],(str,bytes)):
   p=os.fsdecode(args[0])
   if p.endswith('.mjb')or p==str(R/'current/runner.py'):deny()
 sys.addaudithook(open_guard)
 try:
  sys.path[:0]=[str(BASE),str(R/'runs/v1491_priest_dependency_target/site')]
  import numpy as np
  import mujoco as mj
  constructor_types={n:type(getattr(mj.MjModel,n)).__name__ for n in ('from_binary_path','from_xml_path','from_xml_string')}
  class NoModel:
   def __new__(cls,*a,**k):return deny()
   from_binary_path=from_xml_path=from_xml_string=staticmethod(deny)
  for n in ('MjModel','MjData','Renderer'):setattr(mj,n,NoModel)
  for n in ('mj_step','mj_step1','mj_step2','mj_forward','mj_inverse','mj_kinematics','mj_collision','mj_setState'):setattr(mj,n,deny)
  sp=importlib.util.spec_from_file_location('V2312_passive_code_check',BASE/'exec_guard.py');g=importlib.util.module_from_spec(sp);sp.loader.exec_module(g)
  checker=g.ExecGuard(R,files,c['recipes'])
  def pinned(path):
   p=Path(path).absolute();assert p.is_relative_to(R)and '..'not in p.parts
   for q in(p,*p.parents):
    if q==R.parent:break
    if q.is_symlink():
     row=c['aliases'][str(q.relative_to(R))]
     assert os.readlink(q)==row['link']and q.resolve()==R/row['target']and sha(q.resolve().read_bytes())==row['sha256']
   b=p.read_bytes();assert files[str(p.relative_to(R))]==sha(b)
   return p,b
  checker.pinned=pinned
  def audit(event,args):
   if event=='exec'and args[0].co_filename.startswith(str(R)+'/'):receipts.append(checker.check_code(args[0]))
   if event=='subprocess.Popen':assert Path(args[0]).name in ('du','ionice'),'NO_NEW_WORKER_OR_COMPILER'
   if event=='ctypes.dlopen':deny()
  sys.addaudithook(audit)
  def load(name,path):
   p,_=pinned(path);sp=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(sp);sys.modules[name]=m;sp.loader.exec_module(m);return m
  def profile(frame,event,arg):
   if event=='call'and frame.f_code.co_filename.startswith(str(R)+'/'):
    obj=frame.f_locals.get('self');name=frame.f_code.co_name
    if name in {'create_vehicle','initialize','replay','audit','predict','expand','search','minimize'}or(name=='__init__'and obj is not None and any(x in type(obj).__name__ for x in ('Predictor','Expander','Allocator','Reserve','Vehicle','Actor','Renderer'))):deny()
  sys.setprofile(profile)
  context=types.ModuleType('context');context.__file__=str(Path(__file__))
  def remaining(w):return min(w['absolute_deadline_unix']-time.time(),w['hard_stop_monotonic']-time.monotonic())
  w=dict(normal_end_unix=c['deadline_unix']-30,absolute_deadline_unix=c['deadline_unix'],hard_stop_monotonic=time.monotonic()+c['deadline_unix']-time.time(),boot_id=c['boot_id'])
  context.__dict__.update(R=R,C=BASE,O=S,SOURCE=S,OLD=R/'experiments/v1281_partial_reconnection_fixed24',METHOD='PSF',ACTIVE_EXEC_GUARD=None,read=lambda p:json.loads(p.read_bytes()),sha=lambda p:sha(p.read_bytes()),load=load,remaining=remaining,put=deny,admission=deny)
  assert 'context'not in sys.modules;sys.modules['context']=context
  runtime=load('V2312_actual_selected_runtime',BASE/'runtime_binding.py')
  bound=runtime.bind(S/'actual',w,'full',prepared_sources=files)
  import kernel,planner,fast_predict,brake_reserve
  assert kernel.O==planner.O==S/'actual'and planner.library is brake_reserve.library
  assert bound['cached_library_binding']['FFI_loads']==bound['cached_library_binding']['FFI_calls']==0
  domain=load('V2312_real_runtime_assumptions',D/'runtime_domain.py')
  domain.fatal_type(mj.FatalError)
  callbacks={}
  for name in domain.GETTERS:
   fn=getattr(mj,name);assert type(fn)is types.BuiltinFunctionType;callbacks[name]=fn()
  assumptions=domain.values(np.get_printoptions(),np.geterrcall(),callbacks)
  load('V2312_snapshot_definitions_only',D/'snapshot.py')
  load('V2312_original_vehicle_definitions_only',R/'experiments/v858_nav2_verified/vehicle.py')
  load('V2312_original_actor_definitions_only',R/'experiments/v855_renewal_worker/dynamic_scene.py')
  load('V2312_original_replay_definitions_only',R/'experiments/v882_runtime_evidence_repair/physical.py')
  from experiments.v2302_integrated_psf_capability.capacity import estimate
  budget=estimate();assert budget['items']['original_terminal']==33554432
  result.update(passed=True,actual_runtime_bind_returned=True,real_numpy_and_11callback_assumptions=assumptions,callback_handles_all_none={n:v is None for n,v in callbacks.items()},stock_native_error_repr=True,constructor_types_observed_only=constructor_types,cache=bound['cached_library_binding'],selected_aliases={n:getattr(sys.modules[n],'__file__',None)for n in ('kernel','planner','fast_predict','brake_reserve')},future_case_budget=budget,initializer_actor_replay_definitions_imported_only=True)
 except BaseException as e:result.update(first_error=dict(type=type(e).__name__,repr=repr(e),traceback=traceback.format_exc()))
 finally:
  sys.setprofile(None);result.update(closed=True,code_receipts=receipts,forbidden_attempts=denials,wall_s=time.monotonic()-start,scientific_ExecGuard_installed=False,complete_error_init_writer_audit_qualified=False)
  b=(json.dumps(result,separators=(',',':'))+'\n').encode();assert len(b)<=32768
  with(S/'RESULT.json').open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
  print(json.dumps({k:result.get(k)for k in ('passed','first_error','models','native','formal48')}),flush=True)
  for f in reversed(locks):f.close()
 return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
