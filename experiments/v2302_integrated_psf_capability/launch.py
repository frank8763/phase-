import fcntl,json,os,selectors,subprocess,time
from pathlib import Path
from experiments.v2302_integrated_psf_capability.entry import R,S,O,K,LOCKS,read,sha,source_ok,quiesce
from experiments.v2302_integrated_psf_capability.capacity import write_new as save
def close(child,files,total,error):
 quiet=quiesce(child)if child is not None else True
 locks=[]
 try:
  for n in LOCKS:
   f=(R/n).open();locks.append(f);fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  unchanged=source_ok(files);review=sha(R/'REVIEW_PENDING')==K
  p=O/'actual/RESULT.json';result=read(p)if p.is_file()else None
  value=dict(closed=True,passed=bool(quiet and unchanged and review and not error and child is not None and child.returncode==0 and result and result.get('closed')is True and result.get('passed')is True),returncode=child.returncode if child else None,host_error=error,source_unchanged=unchanged,REVIEW_exact=review,owned_process_group_gone=quiet,result_sha256=sha(p)if result else None,console_bytes=total,formal_tasks=0,remote_barrier_closed=False)
  save(O/'COMPLETION.json',value)
 finally:
  for f in reversed(locks):f.close()
 return value
def main():
 if os.sched_getaffinity(0)!={5}:raise ValueError('OWNER_CPU5')
 freeze=read(S/'SOURCE_FREEZE.json')
 from experiments.v2302_integrated_psf_capability.source_evidence import verify_late
 qp=S/'SOURCE_QUALIFICATION.json';rp=S/'REMOTE_READY_RECEIPT.json'
 q=verify_late(qp.read_bytes(),rp.read_bytes(),(S/'SOURCE_FREEZE.json').read_bytes(),freeze['scientific_source_sha256'])
 for row in q['gates'].values():
  n=row['evidence_path']
  assert freeze['files'].get(n)==row['evidence_sha256']and sha(R/n)==row['evidence_sha256']
 assert source_ok(freeze['files'])and sha(R/'REVIEW_PENDING')==K
 assert not(O/'PILOT_ONCE_CLAIM.json').exists()
 assert(O/'execution.lock').is_file()and(O/'actual').is_dir()and not any((O/'actual').iterdir())
 task=read(O/'PILOT_TASK.json');assert task['maximum_control_native']==500 and task['native_limit']==2900
 now=time.time();mono=time.monotonic();assert now<=1795993200
 w=dict(started_unix=now,started_monotonic=mono,normal_end_unix=now+4200,absolute_deadline_unix=now+5400,hard_stop_monotonic=mono+5400,boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())
 from experiments.v2302_integrated_psf_capability.assembly import namespace
 cmd=namespace(R,Path(__file__).with_name('entry.py'),O/'actual')
 save(O/'PILOT_ONCE_CLAIM.json',dict(pid=os.getpid(),start_ticks=Path('/proc/self/stat').read_text().split(') ',1)[1].split()[19],boot_id=w['boot_id'],created_unix=now,attempts=1))
 child=None;total=0;error=None;sel=selectors.DefaultSelector()
 try:
  save(O/'PILOT_WINDOW.json',w)
  save(O/'PILOT_ADMISSION.json',dict(scope='V2302_REAL_PSF_CAPABILITY',models_authorized=True,runtime_exec_binding_admitted=True,assignment=task,source_freeze_sha256=sha(S/'SOURCE_FREEZE.json'),qualification_sha256=sha(qp),ready_receipt_sha256=sha(rp)))
  save(O/'APPROVAL.json',dict(models_authorized=True,absolute_deadline_unix=w['absolute_deadline_unix'],allowed_task_ids=[task['task_id']]))
  child=subprocess.Popen(['taskset','-c','2','nice','-n','19',*cmd],cwd=R,env=dict(os.environ,PHASE_FILTER_METHOD='PSF',PHASE_REPO=str(R)),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
  save(O/'OWNED_CHILD.json',dict(pid=child.pid,start_ticks=Path('/proc',str(child.pid),'stat').read_text().split(') ',1)[1].split()[19],boot_id=w['boot_id']))
  sel.register(child.stdout,selectors.EVENT_READ)
  with(O/'OWNER_CONSOLE.bin').open('xb')as log:
   while sel.get_map():
    if time.monotonic()>w['hard_stop_monotonic']+5:raise TimeoutError('OWNER_DEADLINE')
    for key,_ in sel.select(.25):
     b=os.read(key.fileobj.fileno(),16384)
     if not b:sel.unregister(key.fileobj);continue
     total+=len(b)
     if total>4194304:raise ValueError('LOG_CAP')
     log.write(b);log.flush()
  child.wait(timeout=5)
 except BaseException as e:error=type(e).__name__;raise
 finally:
  sel.close();close(child,freeze['files'],total,error)
 return child.returncode
if __name__=='__main__':raise SystemExit(main())
