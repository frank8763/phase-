"""No-model once-only callback read; no vehicle authority."""
import fcntl,hashlib,json,os,signal,sys,threading,time,traceback
from pathlib import Path
R=Path(__file__).resolve().parents[2]
ONCE='V2324_CALLBACKS_ONLY_ONCE'
CURRENT=R/'CURRENT_EXPERIMENT.json'
REVIEW='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
LOCKS=('runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock')
sha=lambda b:hashlib.sha256(b).hexdigest()

def write_all(stream,raw):
 offset=0
 while offset<len(raw):
  n=stream.write(raw[offset:])
  if type(n)is not int or n<=0:raise OSError('REPORT_WRITE')
  offset+=n
 stream.flush()

def receipt(candidate):
 if candidate.get('scope')!='V2324_NEW_NATIVE_CALLBACK_READONLY_DIAGNOSTIC':
  raise ValueError('COLD_CANDIDATE_SCOPE')
 rec=candidate['recovery']
 if(rec.get('all_actual_remote_Git_blob_block_member_whole_index_SHA')is not True
    or len(rec.get('commit',''))!=40 or not rec.get('release_id')
    or len(rec.get('archive_sha256',''))!=64 or len(rec.get('index_sha256',''))!=64):
  raise ValueError('RECOVERY_REQUIRED')
 required={str(Path(__file__).relative_to(R)),'experiments/v2302_integrated_psf_capability/native_callbacks.py','experiments/v2302_integrated_psf_capability/runtime_domain.py','experiments/v2279_joined_independent_auditor_binding/joined.py','experiments/v2302_integrated_psf_capability/COLD_CALLBACK_ELF_BINDING.json'}
 if set(candidate['files'])!=required or candidate['binding_path']!='experiments/v2302_integrated_psf_capability/COLD_CALLBACK_ELF_BINDING.json':raise ValueError('COLD_CORE_SCHEMA')
 if any(rec['actual_file_SHA'].get(n)!=h for n,h in candidate['files'].items()):raise ValueError('COLD_RECOVERY_COVERAGE')
 if candidate['files'].get(str(Path(__file__).relative_to(R)))!=sha(Path(__file__).read_bytes()):
  raise ValueError('COLD_SELF_SOURCE_SHA')
 for n,h in candidate['files'].items():
  p=R/n
  if '..'in p.parts or not p.is_relative_to(R)or p.is_symlink()or not p.is_file()or sha(p.read_bytes())!=h:
   raise ValueError('COLD_SOURCE_BYTES:'+n)

class ReadOnlySourceLease:
 def __init__(self,files):
  self.files=files;self.owner=(os.getpid(),threading.get_ident());self.active=False
 def pinned(self,path):
  if self.owner!=(os.getpid(),threading.get_ident()):
   raise ValueError('COLD_READONLY_OWNER')
  p=Path(path).absolute()
  if '..'in p.parts or not p.is_relative_to(R):raise ValueError('COLD_PIN_PATH')
  for ancestor in (p,*p.parents):
   if ancestor==R.parent:break
   if ancestor.is_symlink():raise ValueError('COLD_PIN_ALIAS')
  raw=p.read_bytes()
  if self.files.get(str(p.relative_to(R)))!=sha(raw):raise ValueError('COLD_PIN_SHA')
  return p,raw

def main():
 if os.sched_getaffinity(0)!={2}:raise ValueError('COLD_CPU2')
 locks=[]
 for name in LOCKS:
  f=(R/name).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(f)
 if sha((R/'REVIEW_PENDING').read_bytes())!=REVIEW:raise ValueError('REVIEW_CHANGED')
 raw=sys.stdin.buffer.read(1048577)
 if len(raw)>1048576:raise ValueError('PACKET_SIZE')
 candidate=json.loads(raw);receipt(candidate)
 now=time.time();boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
 if candidate['boot_id']!=boot or not 0<candidate['deadline_unix']-now<=180 or candidate['deadline_unix']>1796000400:
  raise ValueError('COLD_BOOT_OR_FIRST_WINDOW')
 existing=json.loads(CURRENT.read_bytes())
 if ONCE in existing:raise ValueError('ONCE_CONSUMED')
 claim=dict(candidate_sha256=sha(raw),attempts=1,pid=os.getpid(),boot_id=boot,
      startticks=Path('/proc/self/stat').read_text().split(') ',1)[1].split()[19])
 existing[ONCE]=claim
 with CURRENT.open('r+b')as f:
  f.seek(0);f.write((json.dumps(existing,ensure_ascii=False,indent=2)+'\n').encode())
  f.truncate();f.flush();os.fsync(f.fileno())
 result=dict(scope=candidate['scope'],passed=False,closed=False,claim=claim,
    model_authority=False,vehicle_Source_qualified=False,formal48=0,
    model_constructor_calls=0,original_native_calls=0,optimizer_calls=0,
    replay_calls=0,scientific_audit_calls=0,native_memory_pread_calls=0,
    callback_getter_calls={},forbidden_attempts=[])
 lease=ReadOnlySourceLease(candidate['files'])
 def deny(label):
  result['forbidden_attempts'].append(label);raise RuntimeError('COLD_FORBIDDEN:'+label)
 def readonly_boundary(event,args):
  if event=='subprocess.Popen':deny('subprocess')
  if event=='open'and args:
   if isinstance(args[0],(str,bytes)):
    n=os.fsdecode(args[0])
    if n.endswith(('.mjb','.xml'))or n==str(R/'current/runner.py'):deny('model_or_runner_file')
    mode=args[1]if len(args)>1 else None;flags=args[2]if len(args)>2 else 0
    writing=(isinstance(mode,str)and any(c in mode for c in 'wax+'))or(isinstance(flags,int)and flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC))
    if writing and n!=str(CURRENT):deny('write')
 def profile(frame,event,arg):
  if event=='call':
   filename=frame.f_code.co_filename
   if filename.startswith(str(R)+'/'):
    lease.pinned(filename)
    if frame.f_code.co_name in {'create_vehicle','initialize','replay','audit','predict','expand','search','minimize'}:
     deny('scientific_body:'+frame.f_code.co_name)
  elif event=='c_call':
   name=getattr(arg,'__name__','')
   if arg is os.pread:result['native_memory_pread_calls']+=1
   if name.startswith(('get_mjcb_','get_mju_user_')):
    result['callback_getter_calls'][name]=result['callback_getter_calls'].get(name,0)+1
   if name in {'from_binary_path','from_xml_path','from_xml_string','MjModel','MjData','Renderer'}:
    deny('model_constructor:'+name)
   if name.startswith(('mj_','mju_','mjr_'))and name not in {'mj_version','mj_versionString'}:
    deny('native_API:'+name)
 sys.addaudithook(readonly_boundary)
 def alarm(*_):raise TimeoutError('FIRST_WINDOW')
 signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,candidate['deadline_unix']-time.time())
 sys.setprofile(profile);lease.active=True
 try:
  for row in candidate['external']:
   p=Path(row['path'])
   if not p.resolve().is_relative_to(Path(sys.prefix).resolve())or p.is_symlink()or p.stat().st_size!=row['bytes']or sha(p.read_bytes())!=row['sha256']:
    raise ValueError('COLD_EXTERNAL_BYTES')
  import numpy as np
  import mujoco as mj
  class NoModel:
   def __new__(cls,*args,**kwargs):return deny('model_constructor')
   from_binary_path=from_xml_path=from_xml_string=staticmethod(lambda *a,**k:deny('model_constructor'))
  for name in ('MjModel','MjData','Renderer'):setattr(mj,name,NoModel)
  if np.__version__!='2.2.6'or mj.__version__!='3.9.0':raise ValueError('COLD_VERSION')
  if int(next(x.split()[1]for x in Path('/proc/self/status').read_text().splitlines()if x.startswith('Threads:')))!=1:
   raise ValueError('COLD_THREADS')
  from experiments.v2302_integrated_psf_capability.native_callbacks import validate
  result['predicate_call_attempts']=1
  value=validate(np,mj,lease,R/candidate['binding_path'],[f.fileno()for f in locks])
  result.update(passed=True,necessary_callback_predicate=value,numpy=np.__version__,
       mujoco=mj.__version__,scientific_ExecGuard_installed=False,
       readonly_source_firewall_installed=True)
 except BaseException as error:
  result['first_error']=dict(type=type(error).__name__,repr=repr(error),traceback=traceback.format_exc())
 finally:
  lease.active=False;sys.setprofile(None);signal.setitimer(signal.ITIMER_REAL,0)
  result.update(closed=True,scientific_prerequisites_qualified=False,
       full_runtime_source_closure_qualified=False)
  report=(json.dumps(result,separators=(',',':'))+'\n').encode()
  write_all(sys.stdout.buffer,b'FULL_COLD_CALLBACK_REPORT '+report)
  latest=json.loads(CURRENT.read_bytes());latest[ONCE]['report_sha256']=sha(report)
  latest[ONCE]['report_bytes']=len(report);latest[ONCE]['closed']=True
  if len(report)<=32768:latest[ONCE]['result']=result
  else:latest[ONCE]['full_report_on_owner_transport_not_local']=True
  with CURRENT.open('r+b')as f:
   f.seek(0);f.write((json.dumps(latest,ensure_ascii=False,indent=2)+'\n').encode())
   f.truncate();f.flush();os.fsync(f.fileno())
  for f in reversed(locks):f.close()
 return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
