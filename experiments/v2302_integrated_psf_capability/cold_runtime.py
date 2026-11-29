"""No-model corrected binding."""
import fcntl,hashlib,json,os,signal,sys,time,traceback,types
from pathlib import Path
R=Path(__file__).resolve().parents[2]
D=Path(__file__).resolve().parent
B=R/'experiments/v2271_joined_initializer_recording_driver'
S=R/'runs/v2326_corrected_context_runtime'
CURRENT=R/'CURRENT_EXPERIMENT.json'
ONCE='V2326_FULL_RUNTIME_ONCE'
sha=lambda b:hashlib.sha256(b).hexdigest()
def emit(result):
 raw=(json.dumps(result,separators=(',',':'))+'\n').encode()
 if len(raw)>1048576:raise ValueError('FULL_REPORT_TRANSPORT_CAP')
 packet=b'FULL_CORRECTED_RUNTIME_REPORT '+raw;offset=0
 while offset<len(packet):
  n=sys.stdout.buffer.write(packet[offset:])
  if type(n)is not int or n<=0:raise OSError('REPORT_WRITE')
  offset+=n
 sys.stdout.buffer.flush()
 return raw
def main():
 if os.sched_getaffinity(0)!={2}:raise ValueError('CPU2_REQUIRED')
 locks=[]
 for n in ('runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock'):
  f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(f)
 if sha((R/'REVIEW_PENDING').read_bytes())!='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66':raise ValueError('REVIEW')
 raw=sys.stdin.buffer.read(1048577)
 if len(raw)>1048576:raise ValueError('CANDIDATE_CAP')
 c=json.loads(raw);rec=c['recovery'];selfname=str(Path(__file__).relative_to(R))
 if c['scope']!='V2326_NEW_CORRECTED_CONTEXT_FULL_NONMODEL_BINDING':raise ValueError('SCOPE')
 if not rec.get('all_actual_remote_Git_blob_block_member_whole_index_SHA')or not rec.get('commit')or not rec.get('release_id'):raise ValueError('REAL_RECOVERY')
 if rec['actual_file_SHA'].get(selfname)!=sha(Path(__file__).read_bytes()):raise ValueError('SELF_RECOVERY')
 if S.exists():raise ValueError('FRESH_OUTPUT_NO_RETRY')
 now=time.time();boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
 if boot!=c['boot_id']or not 0<c['deadline_unix']-now<=180 or c['deadline_unix']>1796000400:raise ValueError('NEW_WINDOW')
 oldpath=R/'runs/v2312_repaired_source_cold_binding/CANDIDATE.json'
 oldraw=oldpath.read_bytes()
 if sha(oldraw)!=c['inherited_candidate_sha256']:raise ValueError('INHERITED_METADATA')
 old=json.loads(oldraw)
 from experiments.v2302_integrated_psf_capability.capacity import inherit
 parent=R/old['inherit_freeze_path'];pr=parent.read_bytes()
 if sha(pr)!=old['inherit_freeze_sha256']:raise ValueError('PARENT_SHA')
 files=dict(inherit(parent,json.loads(pr))['files'],**old['files'])
 files.update(c['delta_files'])
 for n,h in c['delta_files'].items():
  p=R/n
  if '..'in p.parts or not p.is_relative_to(R)or p.is_symlink()or sha(p.read_bytes())!=h:raise ValueError('DELTA_SHA:'+n)
 current=json.loads(CURRENT.read_bytes())
 if ONCE in current:raise ValueError('ONCE_CONSUMED')
 claim=dict(attempts=1,candidate_sha256=sha(raw),pid=os.getpid(),boot_id=boot,startticks=Path('/proc/self/stat').read_text().split(') ',1)[1].split()[19])
 current[ONCE]=claim
 with CURRENT.open('r+b')as f:f.write((json.dumps(current,ensure_ascii=False,indent=2)+'\n').encode());f.truncate();f.flush();os.fsync(f.fileno())
 result=dict(scope=c['scope'],passed=False,claim=claim,formal48=0,models_authorized=False,models=0,native=0,optimizer=0,replay=0,scientific_audit=0,forbidden_attempts=[],code_receipts=[])
 def deny(label):
  result['forbidden_attempts'].append(label);raise RuntimeError('NONMODEL_FIREWALL:'+label)
 def pinned(path):
  p=Path(path).absolute()
  if '..'in p.parts or not p.is_relative_to(R):raise ValueError('PIN_PATH')
  for a in (p,*p.parents):
   if a==R.parent:break
   if a.is_symlink():
    row=old['aliases'][str(a.relative_to(R))]
    if os.readlink(a)!=row['link']or a.resolve()!=R/row['target']or sha(a.resolve().read_bytes())!=row['sha256']:raise ValueError('ALIAS')
  b=p.read_bytes()
  if files.get(str(p.relative_to(R)))!=sha(b):raise ValueError('PIN_SHA:'+str(p))
  return p,b
 def readonly_boundary(event,args):
  if event in {'subprocess.Popen','ctypes.dlopen','os.system','os.posix_spawn'}:deny(event)
  if event=='open'and args and isinstance(args[0],(str,bytes)):
   p=Path(os.fsdecode(args[0])).absolute();mode=args[1]if len(args)>1 else None;flags=args[2]if len(args)>2 else 0
   if p.suffix in {'.mjb','.xml'}or p==R/'current/runner.py':deny('model_file')
   writing=(isinstance(mode,str)and any(x in mode for x in 'wax+'))or(isinstance(flags,int)and flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC))
   allowed={CURRENT,S/'analytical_cache/1d946e4ed4b6172d3b54.so',S/'analytical_cache/analytical_655fe4d524b65e04.so'}
   if writing and p not in allowed:deny('write:'+str(p))
  if event=='os.mkdir'and Path(args[0]).absolute()not in {S,S/'analytical_cache'}:deny('mkdir')
 def profile(frame,event,arg):
  if event=='call'and frame.f_code.co_filename.startswith(str(R)+'/'):
   name=frame.f_code.co_name;obj=frame.f_locals.get('self')
   if name in {'create_vehicle','initialize','replay','audit','predict','expand','search','minimize','execute','install'}or(name=='__init__'and obj is not None and any(x in type(obj).__name__ for x in ('Predictor','Expander','Allocator','Reserve','Vehicle','Actor','Renderer'))):deny('body:'+name)
  elif event=='c_call':
   name=getattr(arg,'__name__','')
   if name in {'from_binary_path','from_xml_path','from_xml_string','MjModel','MjData','Renderer'}or name.startswith(('mj_','mju_','mjr_')):deny('native:'+name)
 def alarm(*_):raise TimeoutError('NEW_DIAGNOSTIC_WINDOW')
 signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,c['deadline_unix']-time.time())
 sys.path[:0]=[str(B),str(R/'runs/v1491_priest_dependency_target/site')]
 sys.addaudithook(readonly_boundary);sys.setprofile(profile)
 try:
  for row in c['external']:
   p=Path(row['path'])
   if not p.resolve().is_relative_to(Path(sys.prefix))or p.stat().st_size!=row['bytes']or sha(p.read_bytes())!=row['sha256']:raise ValueError('EXTERNAL')
  import numpy as np
  import mujoco as mj
  class NoModel:
   def __new__(cls,*a,**k):return deny('model')
   from_binary_path=from_xml_path=from_xml_string=staticmethod(lambda *a,**k:deny('model'))
  for n in ('MjModel','MjData','Renderer'):setattr(mj,n,NoModel)
  from experiments.v2302_integrated_psf_capability import callback_entry as route
  ctx,gmod=route.select(files,c['descriptor'])
  ctx.safe_path=lambda p:pinned(p)[0]
  ctx.O=S;ctx.SOURCE=S;ctx.GLOBAL_LOCK_FDS=tuple(f.fileno()for f in locks)
  ctx.put=lambda *a,**k:deny('context_write')
  checker=gmod.ExecGuard(R,files,old['recipes']);checker.pinned=pinned
  def code_boundary(event,args):
   if event=='exec'and args[0].co_filename.startswith(str(R)+'/'):result['code_receipts'].append(checker.check_code(args[0]))
  sys.addaudithook(code_boundary)
  result['dispatch_returned']=True
  S.mkdir()
  window=dict(normal_end_unix=c['deadline_unix']-20,absolute_deadline_unix=c['deadline_unix'],hard_stop_monotonic=time.monotonic()+c['deadline_unix']-time.time(),boot_id=boot)
  runtime=ctx.load('V2326_selected_full_runtime',B/'runtime_binding.py')
  bound=runtime.bind(S,window,'full',prepared_sources=files)
  import kernel,planner,fast_predict,brake_reserve
  if kernel.O!=S or planner.O!=S or planner.library is not brake_reserve.library:raise ValueError('ALIAS_BINDING')
  result.update(passed=True,runtime_bind_returned=True,cache=bound['cached_library_binding'],numpy=np.__version__,mujoco=mj.__version__,corrected_context=True)
 except BaseException as e:result['first_error']=dict(type=type(e).__name__,repr=repr(e),traceback=traceback.format_exc())
 finally:
  sys.setprofile(None);signal.setitimer(signal.ITIMER_REAL,0)
  result.update(closed=True,scientific_ExecGuard_installed=False,vehicle_Source_qualified=False,writer_init_replay_auditor_qualified=False)
  report=emit(result)
  latest=json.loads(CURRENT.read_bytes());latest[ONCE].update(closed=True,report_sha256=sha(report),report_bytes=len(report))
  if len(report)<=32768:latest[ONCE]['result']=result
  with CURRENT.open('r+b')as f:f.write((json.dumps(latest,ensure_ascii=False,indent=2)+'\n').encode());f.truncate();f.flush();os.fsync(f.fileno())
  for f in reversed(locks):f.close()
 return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
