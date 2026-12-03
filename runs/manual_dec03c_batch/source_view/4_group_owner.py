import argparse as T,importlib.util,json as U,os as V
from pathlib import Path as W
import selectors as X,signal as Y,subprocess as Z,sys,time
from experiments.manual_four_lane.owner_budget import CONSOLE_CAP
from experiments.manual_dec01_memory import night
R=W(__file__).resolve().parents[2]
HERE=W(__file__).resolve().parent
LANES={'PSF':0,'PCBF':1,'SCCR':2,'PRIEST':3}
SOURCE=R/'runs'/('manual_four_lane_production_wire' if V.environ.get('PHASE_UNIFIED_PSF_ROOT')=='wire' else 'manual_four_lane_production')
NEW_VEHICLE_CUTOFF=1796011200.0
OVERALL_CUTOFF=1796018400.0
def identity(pid):
 return dict(pid=pid,start_ticks=W('/proc',str(pid),'stat').read_text().split(') ',1)[1].split()[19],boot_id=W('/proc/sys/kernel/random/boot_id').read_text().strip())
def save(path,value,*,exclusive=False):
 P=(U.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
 if len(P)>65536:
  raise ValueError('OWNER_METADATA64KIB')
 with W(path).open('xb'if exclusive else'wb')as f:
  if f.write(P)!=len(P):
   raise OSError('OWNER_SHORT_WRITE')
  f.flush()
  V.fsync(f.fileno())
 fd=V.open(W(path).parent,V.O_RDONLY|V.O_DIRECTORY)
 try:
  V.fsync(fd)
 finally:
  V.close(fd)
def context(method,task_id):
 V.environ.update(PHASE_FILTER_METHOD=method,PHASE_TASK_ID=task_id,PHASE_REPO=str(R))
 G='manual_group_preflight_'+method
 H=importlib.util.spec_from_file_location(G,HERE/'context.py')
 t=importlib.util.module_from_spec(H)
 H.loader.exec_module(t)
 return t
def preflight(method,task_id):
 c=context(method,task_id)
 (D,q,m)=c.source_prerequisites()
 I=c.frozen(c.O/'PILOT_TASK.json',D['files'])
 c.registered_task(I)
 c.frozen(c.O/'LIMITS_DRAFT.json',D['files'])
 for G in('PILOT_ONCE_CLAIM.json','PILOT_WINDOW.json','PILOT_ADMISSION.json',
          'APPROVAL.json','execution.lock','OWNED_CHILD.json','COMPLETION.json'):
  if(c.O/G).exists():
   raise ValueError('NO_RETRY_EXISTING_OWNER:'+G)
 if(c.O/'actual').exists()and any((c.O/'actual').iterdir()):
  raise ValueError('NO_REUSE_NONEMPTY_ACTUAL_OUTPUT')
 for(n,h)in D['files'].items():
  if c.sha(R/n)!=h:
   raise ValueError('FRESH_SOURCE_CHANGED:'+n)
 from experiments.manual_four_lane.method_artifacts import body_binding,body_record
 if body_record(c,D['files'])!=body_binding(method,c.CAPTURE_LAYOUT,c.native_prediction_selected()):
  raise ValueError('METHOD_DERIVED_BODY_DESCRIPTOR_CHANGED')
 d=c.frozen(c.SOURCE/'GROUP_RESERVATION.json',D['files'])
 from experiments.manual_four_lane.owner_budget import require_reservation
 authority=c.frozen(c.SOURCE/'AUTHORIZATION.json',D['files']) if d.get('selected_method') else None
 s=require_reservation(d,remaining_authority=authority)
 intended=(authority.get('departure_qualification_task') if c.DEPARTURE_QUALIFICATION
           else (authority.get('formal_assignments')or{}).get(method)) if authority else None
 matched=c.SOURCE.name in night.BY_ROOT
 if matched and not c.DEPARTURE_QUALIFICATION:
  night.verify_versions()
  ids=authority.get('formal_task_ids')
  if ids!=list(night.IDS) or task_id not in ids:
   raise ValueError('FROZEN_MATCHED_ASSIGNMENT_REQUIRED')
  intended=task_id
 if authority is not None and (d['selected_method']!=method or intended!=task_id):
  raise ValueError('REMAINING_ROUND_EXACT_ASSIGNMENT_REQUIRED')
 if authority is not None:
  cohort_path=R/authority['cohort_path']
  cohort=c.frozen(cohort_path,D['files'])
  if (c.sha(cohort_path)!=authority['cohort_sha256'] or cohort.get('scope')!='FRESH_MATCHED_FOUR_METHOD_COHORT'
      or method not in cohort['methods'] or (not c.DEPARTURE_QUALIFICATION and task_id not in cohort['tasks'])):
   raise ValueError('REMAINING_FORMAL_MATCHED_COHORT_REQUIRED')
  from experiments.manual_dec01_remaining.priest_departure import SOURCE_NAMES
  if c.SOURCE.name in SOURCE_NAMES and not c.DEPARTURE_QUALIFICATION:
   from experiments.manual_dec01_remaining.departure_gate import verify_admission
   verify_admission(c.SOURCE,D['snapshot_sha256'])
 if d.get('actual_original702_and5linktext_verified')is not True or d.get('cpu_by_method')!=LANES or d.get('boot_id')!=identity(V.getpid())['boot_id']:
  raise ValueError('FRESH_FOUR_LANE_CAPACITY_PROOF_REQUIRED')
 return(c,D,q,m,I,s)
def physical_approval(context, assignment, deadline):
 registered_id=assignment['task_id']
 if registered_id!=context.TASK_ID:
  raise ValueError('PHYSICAL_APPROVAL_DOES_NOT_MATCH_FROZEN_ASSIGNMENT')
 return dict(models_authorized=True,absolute_deadline_unix=deadline,
             allowed_task_ids=[registered_id])

def require_unconsumed_formal(method, assignment):
 for path in sorted((R/'runs').glob(f'manual_dec03c_batch_*/assignments/{method}/{assignment}/PILOT_ONCE_CLAIM.json')):
  if U.loads(path.read_bytes()).get('formal_assignment') is True:
   raise ValueError('REGISTERED_FORMAL_ASSIGNMENT_ALREADY_CONSUMED:'+str(path.relative_to(R)))

def quiesce(process):
 for S in(Y.SIGINT,Y.SIGTERM,Y.SIGKILL):
  if process.poll()is not None:
   return
  try:
   V.killpg(process.pid,S)
  except ProcessLookupError:
   return
  try:
   process.wait(timeout=5)
  except Z.TimeoutExpired:
   continue
 process.wait(timeout=5)
def batch_deadlines(prepared, now):
 from experiments.manual_four_lane_batch.qualification import CLOSE, CUTOFF
 from experiments.manual_four_lane_batch.production_capacity import REMAINING_METHODS
 if prepared and all(values[0].SOURCE.name in night.BY_ROOT for values in prepared.values()):
  return night.deadlines(prepared,now)
 if not prepared:
  raise ValueError('NO_ADMITTED_FILTER_FOR_FORMAL_GROUP')
 for method,(context,core,*_)in prepared.items():
  remaining=REMAINING_METHODS.get(context.SOURCE.name)==method
  if (not (method in {'PSF','PCBF'} or remaining) or core.get('capture_layout')!='PHREC1_BATCH'
      or not context.SOURCE.name.startswith('manual_dec01_')):
   raise ValueError('FROZEN_BATCH_FILTER_OWNER_REQUIRED')
  authority=context.frozen(context.SOURCE/'AUTHORIZATION.json',core['files'])
  if remaining:
   start=authority.get('new_vehicle_cutoff_unix')
   end=authority.get('latest_close_unix')
   if (len(prepared)!=1 or authority.get('user_explicitly_authorized') is not True
       or authority.get('all_six_actual_gates_required') is not True
       or authority.get('one_lane_at_a_time') is not True or authority.get('methods')!=[method]
       or type(start) is not int or type(end) is not int or not now<start<end or now+5400>end):
    raise ValueError('REMAINING_ROUND_FRESH_BOUNDED_AUTHORITY_REQUIRED')
   return start,end
  if (authority.get('user_explicitly_authorized') is not True
      or authority.get('all_six_actual_gates_required') is not True
      or authority.get('start_first_admitted_method') is not True
      or authority.get('concurrent_formal_only_for_independently_admitted_methods') is not True
      or method not in authority.get('methods',())
      or authority.get('new_vehicle_cutoff_unix')!=CUTOFF
      or authority.get('latest_close_unix')!=CLOSE):
   raise ValueError('FORMAL_BATCH_OWNER_AUTHORITY_MISMATCH')
 if now>=CUTOFF or now+5400>CLOSE:
  raise ValueError('FULL_FORMAL_BATCH_WINDOW_CLOSED')
 return CUTOFF,CLOSE

def run(task_id, *, unified_first=False, batch_assignments=None, departure_qualification=False):
 if V.sched_getaffinity(0)!={5}:
  raise ValueError('GROUP_OWNER_CPU5_ONLY')
 N=time.time()
 batch = batch_assignments is not None
 selection=V.environ.get('PHASE_UNIFIED_PSF_ROOT','')
 from experiments.manual_four_lane_batch.production_capacity import REMAINING_METHODS, REMAINING_SOURCES
 remaining=selection.removeprefix('batch-') in REMAINING_SOURCES
 matched_group=selection=='batch-matched-group'
 method_set={REMAINING_METHODS[REMAINING_SOURCES[selection.removeprefix('batch-')]]} if remaining else {'PSF','PCBF'}
 if matched_group:
  method_set=set(LANES)
 if batch and (unified_first or task_id is not None or not batch_assignments
               or not set(batch_assignments)<=method_set
               or (remaining and len(batch_assignments)!=1)
               or not selection.startswith('batch-')):
  raise ValueError('EXACT_FORMAL_BATCH_ASSIGNMENT_SELECTION')
 if not (unified_first or batch) and N>=NEW_VEHICLE_CUTOFF:
  raise ValueError('NO_NEW_VEHICLES_AFTER_MONDAY12')
 from experiments.manual_dec01_remaining.priest_departure import qualification, SELECTIONS
 if departure_qualification:
  if selection not in SELECTIONS or batch_assignments!={'PRIEST':qualification(REMAINING_SOURCES[selection.removeprefix('batch-')])[0]}:
   raise ValueError('EXACT_PRIEST_DEPARTURE_QUALIFICATION_ASSIGNMENT_REQUIRED')
 if matched_group or selection=='batch-matched-priest':
  night.check_service()
 elif selection in SELECTIONS:
  from experiments.manual_dec01_remaining.departure_supervisor import require_service
  require_service()
 if departure_qualification:
  V.environ['PHASE_PRIEST_DEPARTURE_QUALIFICATION']='1'
 else:
  V.environ.pop('PHASE_PRIEST_DEPARTURE_QUALIFICATION',None)
 formal=unified_first or (batch and not departure_qualification)
 def stop_signal(signum,frame):
  raise KeyboardInterrupt('GROUP_OWNER_SIGNAL:'+str(signum))
 Y.signal(Y.SIGTERM,stop_signal)
 C={}
 o={}
 assignments = batch_assignments if batch else dict.fromkeys(('PSF',) if unified_first else LANES, task_id)
 for method,assignment in assignments.items():
  try:
   if batch and formal:
    require_unconsumed_formal(method,assignment)
   if matched_group:
    V.environ['PHASE_UNIFIED_PSF_ROOT']='batch-matched-'+method.lower()
   C[method]=preflight(method,assignment)
  except Exception as e:
   o[method]=str(e) if isinstance(e,FileNotFoundError) else repr(e)
 if not C:
  print(U.dumps(dict(scope='OVERNIGHT_GROUP_NO_READY_METHOD',refused=o,algorithm_starts=0,formal48=0,source_or_runtime_once_claims=0)),flush=True)
  return 2
 close_cutoff=OVERALL_CUTOFF
 start_cutoff=NEW_VEHICLE_CUTOFF
 if batch:
  start_cutoff,close_cutoff=batch_deadlines(C,time.time())
 if unified_first:
  c,core,*_=C['PSF']
  auth=c.frozen(SOURCE/'PSF_PACKED90_AUTHORIZATION.json',core['files'])
  if (auth.get('scope') not in {'NEW_USER_AUTHORIZED_UNIFIED_PSF_QUALIFICATION','NEW_USER_AUTHORIZED_UNIFIED_PSF_WIRE_QUALIFICATION'}
      or auth.get('first_formal_task')!=task_id or auth.get('first_formal_method')!='PSF'
      or auth.get('latest_close_unix')!=1796032800 or core.get('index_format')!='sha256_bound_gzip'):
   raise ValueError('EXPLICIT_NEW_FIRST_FORMAL_AUTHORIZATION_REQUIRED')
  close_cutoff=auth['latest_close_unix']
  start_cutoff=close_cutoff-5400
 from experiments.v2334_four_lane_io.entry_support import Group
 from experiments.v2302_integrated_psf_capability.assembly import namespace
 B=Group()
 g={}
 p={}
 l=None
 k=X.DefaultSelector()
 try:
  s=next(iter(C.values()))[-1]
  if matched_group:
   night.reserve(C)
  elif any((v[-1]!=s for v in C.values())):
   raise ValueError('GROUP_CAPACITY_PROOFS_DIFFER')
  for(method,(c,D,q,m,I,_))in C.items():
   N=time.time()
   F=time.monotonic()
   if N>=start_cutoff:
    raise ValueError('ADMISSION_CUTOFF_DURING_GROUP_START')
   E=min(N+5400,close_cutoff)
   if E-N<5400:
    raise ValueError('FULL_ORIGINAL5400S_ROUND_NO_LONGER_FITS')
   if batch and formal:
    require_unconsumed_formal(method,c.TASK_ID)
   approval=physical_approval(c,I,E)
   O=c.O/'actual'
   O.mkdir(exist_ok=True)
   with (c.O/'execution.lock').open('xb') as local_lock:
    V.fsync(local_lock.fileno())
   y=dict(started_unix=N,started_monotonic=F,normal_end_unix=N+4200,absolute_deadline_unix=E,hard_stop_monotonic=F+(E-N),boot_id=identity(V.getpid())['boot_id'])
   A=dict(**identity(V.getpid()),created_unix=N,attempts=1,method=method,task_id=c.TASK_ID,source_freeze_sha256=c.sha(c.SOURCE/'SOURCE_FREEZE.json'),formal_assignment=formal)
   save(c.O/'PILOT_ONCE_CLAIM.json',A,exclusive=True)
   save(c.O/'PILOT_WINDOW.json',y,exclusive=True)
   save(c.O/'PILOT_ADMISSION.json',dict(scope='MANUAL_FOUR_LANE_SCIENTIFIC_RUN',models_authorized=True,runtime_exec_binding_admitted=True,assignment=I,source_freeze_sha256=A['source_freeze_sha256'],qualification_sha256=c.sha(c.METHOD_SOURCE/'SOURCE_QUALIFICATION.json'),ready_receipt_sha256=c.sha(c.METHOD_SOURCE/'REMOTE_READY_RECEIPT.json')),exclusive=True)
   save(c.O/'APPROVAL.json',approval,exclusive=True)
   j=B.endpoint(method)
   J=['taskset','-c',str(LANES[method]),'nice','-n','19',*namespace(R,HERE/'entry.py',O)]
   K=dict(V.environ,PHASE_FILTER_METHOD=method,PHASE_TASK_ID=c.TASK_ID,PHASE_REPO=str(R),CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
   if matched_group:
    K.update(PHASE_BATCH_SOURCE='matched-'+method.lower(),PHASE_UNIFIED_PSF_ROOT='batch-matched-'+method.lower())
   process=Z.Popen(J,cwd=R,env=K,stdin=j,stdout=Z.PIPE,stderr=Z.STDOUT,start_new_session=True)
   g[method]=dict(process=process,context=c,window=y,bytes=0,source=D['files'],identity=identity(process.pid),console_cap_exceeded=False)
   save(c.O/'OWNED_CHILD.json',g[method]['identity'],exclusive=True)
   M=(c.O/'OWNER_CONSOLE.bin').open('xb')
   p[method]=M
   k.register(process.stdout,X.EVENT_READ,method)
   B.attach(method,process)
  while k.get_map():
   for(method,Q)in g.items():
    if time.monotonic()>Q['window']['hard_stop_monotonic']+5 and Q['process'].poll()is None:
     Q['hard_deadline_termination']=True
     quiesce(Q['process'])
   for(L,_)in k.select(0.25):
    method=L.data
    Q=g[method]
    a=CONSOLE_CAP-Q['bytes']
    if a<=0:
     Q['console_cap_exceeded']=True
     quiesce(Q['process'])
     k.unregister(L.fileobj)
     continue
    b=V.read(L.fileobj.fileno(),min(16384,a))
    if not b:
     k.unregister(L.fileobj)
     continue
    if p[method].write(b)!=len(b):
     raise OSError('OWNER_CONSOLE_SHORT_WRITE')
    Q['bytes']+=len(b)
  for Q in g.values():
   Q['process'].wait(timeout=5)
 except BaseException as e:
  l=repr(e)
  for Q in g.values():
   quiesce(Q['process'])
  raise
 finally:
  k.close()
  for M in p.values():
   M.flush()
   V.fsync(M.fileno())
   M.close()
  try:
   for(method,Q)in g.items():
    c=Q['context']
    process=Q['process']
    path=c.O/'actual/RESULT.json'
    x=c.read(path)if path.is_file()else None
    save(c.O/'COMPLETION.json',dict(closed=True,returncode=process.returncode,host_error=l,method=method,task_id=c.TASK_ID,owner_identity=Q['identity'],console_bytes=Q['bytes'],console_cap_exceeded=Q['console_cap_exceeded'],hard_deadline_termination=Q.get('hard_deadline_termination',False),source_unchanged=all((c.sha(R/n)==h for(n,h)in Q['source'].items())),result_sha256=c.sha(path)if x else None,passed=bool(not l and process.returncode==0 and x and x.get('passed')),actual_native=x.get('new_actual_native')if x else None,replay_native=x.get('own_replay_native')if x else None,whole_navigation_passed=x.get('whole_navigation_passed')if x else None,remote_barrier_closed=False,formal_assignment=formal,formal_completion_not_claimed=True))
  finally:
   for(u,z)in B.pending.values():
    u.close()
    z.close()
   B.pending.clear()
   for Q in g.values():
    if Q['process'].poll()is None:
     quiesce(Q['process'])
   B.close()
 print(U.dumps(dict(scope='OVERNIGHT_ORIGINAL_OWNER_GROUP_CLOSED',launched_owners=list(g),refused_before_launch=o,formal_completion_not_claimed=True,remote_barrier_closed=False)),flush=True)
 return int(any((r['process'].returncode for r in g.values())))
if __name__=='__main__':
 w=T.ArgumentParser()
 registered=['common_%02d'%i for i in range(1,13)]+list(night.IDS)
 w.add_argument('--task',choices=registered)
 w.add_argument('--unified-first',action='store_true')
 w.add_argument('--batch-psf',choices=registered)
 w.add_argument('--batch-pcbf',choices=registered)
 w.add_argument('--batch-sccr',choices=registered)
 w.add_argument('--batch-priest',choices=registered)
 w.add_argument('--priest-departure-qualification',action='store_true')
 args=w.parse_args()
 selected={method:assignment for method in LANES if (assignment:=getattr(args,'batch_'+method.lower()))}
 if bool(selected)==bool(args.task):
  w.error('Select --task or explicit batch assignments')
 raise SystemExit(run(args.task,unified_first=args.unified_first,batch_assignments=selected or None,
                      departure_qualification=args.priest_departure_qualification))
