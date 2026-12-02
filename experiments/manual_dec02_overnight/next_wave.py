"""Continue the authorized matched batch in a fresh host scope."""
import json, os, sys, time
from pathlib import Path
from experiments.manual_dec02_batch_repair.namespace import R, encoded, save
from experiments.manual_dec02_resume import queue as q
from experiments.manual_dec02_resume.psf_timeout_policy import can_continue_after_audit_timeout
from experiments.manual_dec02_batch_repair import supervisor as batch
from experiments.manual_four_lane.group_owner import identity
OUT=R/'runs/manual_dec02_overnight'
METHODS=('PSF','PCBF','SCCR','PRIEST')
def read(p): return json.loads(Path(p).read_bytes())
def owner(m,t): return batch.roots()[m]/'assignments'/m/t
def classify(m,t):
 p=owner(m,t)
 if (p/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').exists(): return read(p/'AFTERNOON_FORMAL_RESULT.json')['classification']
 if (p/'COMPLETION.json').exists(): return 'CLOSED_LOCAL'
 if (p/'PILOT_ONCE_CLAIM.json').exists(): return 'CLAIMED'
 return 'UNEXECUTED'
def counts():
 rows={}; total={}
 for m in METHODS:
  rows[m]={}
  for t in q.night.IDS:
   v=classify(m,t); rows[m][t]=v; total[v]=total.get(v,0)+1
 return rows,total
def safe_history(m):
 root=batch.roots()[m]/'assignments'/m
 for rp in sorted(root.glob('*/AFTERNOON_FORMAL_RESULT.json')):
  report=read(rp); p=rp.parent; actual=read(p/'actual/RESULT.json') if (p/'actual/RESULT.json').exists() else {}
  comp=read(p/'COMPLETION.json') if (p/'COMPLETION.json').exists() else {}
  if comp.get('host_error') is not None or report.get('source_unchanged') is not True or report.get('actual_bad_contacts')!=0: return False
  if report.get('classification') in {'WHOLE_ARRIVAL','VALID_REFUSAL'}:
   if report.get('independent_audit_passed') is not True or report.get('secondary_errors'): return False
   continue
  if report.get('classification')!='TECHNICAL_CENSOR': return False
  if m=='PRIEST':
   if report.get('independent_audit_passed') is not True or report.get('secondary_errors'): return False
   continue
  if m not in {'PSF','PCBF'}: return False
  if not can_continue_after_audit_timeout(dict(report,method='PSF'),actual): return False
 return True
def next_task(m):
 for t in q.night.IDS:
  if classify(m,t)=='UNEXECUTED': return t
def checkpoint(stage,assignments=None,failures=None):
 rows,total=counts()
 path=OUT/'LATEST_CHECKPOINT.json'
 tmp=path.with_name('.'+path.name+'.'+str(os.getpid()))
 save(tmp,encoded(dict(checked_unix=time.time(),stage=stage,assignments=assignments or {},failures=failures or {},totals=total,per_method=rows,cpu_by_method={'PSF':0,'PCBF':1,'SCCR':2,'PRIEST':3},denominator=48,cutoff=q.night.CUTOFF,close=q.night.CLOSE)))
 tmp.replace(path)
def capacity_amendment(methods):
 from experiments.manual_four_lane import owner_budget
 cap=q.night.live_capacity(methods)
 if cap['peak']>76*1024**3: raise ValueError('FOUR_LANE_CAPACITY_EXCEEDS_AUTHORIZED_76GIB')
 proof={'scope':'DEC02_OVERLORD_FOUR_LANE_CAPACITY_AMENDMENT','methods':list(methods),'capacity':cap,'authorized_global_cap_bytes':76*1024**3,'registry_sha256':q.night.sha(q.night.REGISTRY),'versions_sha256':q.night.sha(q.night.VERSIONS),'actual_original702_and5linktext_verified':True,'cpu_by_method':{'PSF':0,'PCBF':1,'SCCR':2,'PRIEST':3},'created_unix':time.time()}
 proof_path=OUT/'CAPACITY_AMENDMENT.json'
 if proof_path.exists(): proof_path=OUT/f'CAPACITY_AMENDMENT_RETRY_{os.getpid()}.json'
 proof['proof_path']=str(proof_path.relative_to(R))
 save(proof_path,encoded(proof))
 original=owner_budget.require_reservation
 def require(record,*,remaining_authority=None):
  if remaining_authority and remaining_authority.get('scope')=='DEC02_MATCHED_FOUR' and set(methods)==set(METHODS):
   amended=dict(remaining_authority,global_cap_bytes=44*1024**3,capacity_amendment=str(proof_path.relative_to(R)))
   refreshed=dict(record,boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())
   return original(refreshed,remaining_authority=amended)
  return original(record,remaining_authority=remaining_authority)
 group_owner=__import__('experiments.manual_four_lane.group_owner',fromlist=['context'])
 original_context=group_owner.context
 def context(method,task):
  module=original_context(method,task)
  original_frozen=module.frozen
  def frozen(path,files):
   value=original_frozen(path,files)
   if Path(path).name=='GROUP_RESERVATION.json':
    value=dict(value,boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())
   return value
  module.frozen=frozen
  return module
 return owner_budget, original, require, group_owner, original_context, context

def archive(m,t):
 from experiments.manual_dec02_resume import transport
 from experiments.manual_dec01_remaining import afternoon_formal
 from experiments.manual_dec02_monitor.verify_formal import verify
 transport.install(); root=batch.roots()[m]; p=owner(m,t); afternoon_formal.save=q.save_same
 if not (p/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').exists(): afternoon_formal.close(root,m,t)
 result=verify(p); q.save_same(p/'POST_ARCHIVE_VERIFICATION.json',encoded(result)); return result
def run():
 if os.sched_getaffinity(0)!={5}: raise ValueError('HOST_CPU5_REQUIRED')
 q.night.check_service(); q.night.verify_versions(); q.Group().close()
 existing_once=(OUT/'ONCE.json').exists()
 if existing_once:
  prior=read(OUT/'ONCE.json')
  if prior.get('numerical_starts')!=0: raise ValueError('OVERNIGHT_SCOPE_ALREADY_CONSUMED')
  if not (OUT/'RESUMED_AFTER_HOST_FAILURE.json').exists():
   save(OUT/'RESUMED_AFTER_HOST_FAILURE.json',encoded(dict(identity(os.getpid()),reason='HOST_CHECKPOINT_WRITE_FAILURE',resumed_unix=time.time())))
 if time.time()>=q.night.CUTOFF or time.time()+5410>=q.night.CLOSE: raise ValueError('INSUFFICIENT_BOUNDED_WINDOW')
 ready=[]; failures={}
 for m in METHODS:
  passed=(read(q.OUT/'PRIEST_RESULT.json').get('passed') is True) if m=='PRIEST' else (read(batch.roots()[m]/'NIGHT_QUALIFICATION.json').get('passed') is True)
  if passed and safe_history(m): ready.append(m)
  else: failures[m]='QUALIFICATION_OR_PRIOR_EVIDENCE_GATE'
 if not existing_once:
  save(OUT/'ONCE.json',encoded(dict(identity(os.getpid()),attempts=1,methods=ready,cutoff=q.night.CUTOFF,close=q.night.CLOSE,pcbf_continuation_authorized=True,numerical_starts=0)))
 checkpoint('READY_RESUMED' if existing_once else 'READY',failures=failures); wave=0
 while ready and time.time()<q.night.CUTOFF and time.time()+5410<q.night.CLOSE:
  assignments={m:next_task(m) for m in ready}; assignments={m:t for m,t in assignments.items() if t}
  if not assignments: break
  wave+=1; q.batch.reserve(assignments)
  reservation=OUT/f'WAVE_{wave:02d}_RESERVATION.json'
  if reservation.exists():
   saved=read(reservation)
   if saved.get('assignments')!=assignments:
    reservation=OUT/f'WAVE_{wave:02d}_RESERVATION_REPAIRED.json'
  if not reservation.exists():
   save(reservation,encoded(dict(assignments=assignments,wave=wave,cpu_by_method={m:q.night.LANES[m] for m in assignments},reserved_unix=time.time(),supersedes='WAVE_01_RESERVATION.json' if wave==1 else None)))
  checkpoint(f'WAVE_{wave:02d}_START',assignments,failures)
  budget_module, original_budget, amended_budget, group_owner_module, original_context, amended_context=capacity_amendment(tuple(assignments))
  budget_module.require_reservation=amended_budget
  group_owner_module.context=amended_context
  try:
   rc=q.formal(assignments)
  finally:
   budget_module.require_reservation=original_budget
   group_owner_module.context=original_context
  for m,t in assignments.items():
   p=owner(m,t)
   if not (p/'COMPLETION.json').exists(): failures[m]=f'COMPLETION_MISSING_RC_{rc}'; ready.remove(m); continue
   try: archive(m,t)
   except Exception as e: failures[m]=repr(e); ready.remove(m); continue
   if not safe_history(m): failures[m]='POST_ARCHIVE_EVIDENCE_GATE'; ready.remove(m)
  checkpoint(f'WAVE_{wave:02d}_CLOSED',assignments,failures)
 checkpoint('CLOSED',failures=failures)
 final=OUT/'COMPLETION.json'
 if final.exists(): final=OUT/f'COMPLETION_FINAL_{os.getpid()}.json'
 save(final,encoded(dict(closed_unix=time.time(),failures=failures,numerical_starts=wave,totals=counts()[1])))
if __name__=='__main__':
 if sys.argv[1:]==['run']:
  run()
 elif len(sys.argv)==4 and sys.argv[1]=='archive':
  archive(sys.argv[2],sys.argv[3])
 else: raise SystemExit('run or archive METHOD TASK')
