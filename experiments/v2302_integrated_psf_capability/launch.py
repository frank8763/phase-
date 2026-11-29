"""One admitted owner."""
import hashlib
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import time
R = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
S = R / 'runs/v2302_integrated_psf_capability'
O = S / 'assignments/PSF/psf_500_normal_complete_stop'

def read(p):
 from experiments.v2302_integrated_psf_capability.capacity import inherit
 return inherit(p, json.loads(p.read_bytes()))

def sha(p):
 return hashlib.sha256(p.read_bytes()).hexdigest()
from experiments.v2302_integrated_psf_capability.capacity import write_new as save

def main():
 if os.sched_getaffinity(0) != {5}:
  raise ValueError('OWNER_CPU5')
 freeze = read(S / 'SOURCE_FREEZE.json')
 from experiments.v2302_integrated_psf_capability.source_evidence import verify_late
 qp = S / 'SOURCE_QUALIFICATION.json'
 rp = S / 'REMOTE_READY_RECEIPT.json'
 q = verify_late(qp.read_bytes(), rp.read_bytes(), (S / 'SOURCE_FREEZE.json').read_bytes(), freeze['scientific_source_sha256'])
 for row in q['gates'].values():
  n = row['evidence_path']
  if freeze['files'].get(n) != row['evidence_sha256'] or sha(R / n) != freeze['files'][n]:
   raise ValueError('V2302_GATE_NOT_FROZEN')
 if not all((sha(R / n) == h for (n, h) in freeze['files'].items())):
  raise ValueError('SOURCE_CHANGED_BEFORE_ONCE')
 if (O / 'PILOT_ONCE_CLAIM.json').exists():
  raise ValueError('V2302_ONCE_ALREADY_CONSUMED')
 task = read(O / 'PILOT_TASK.json')
 if task['maximum_control_native'] != 500 or task['native_limit'] != 2900:
  raise ValueError('TASK_PROFILE')
 (now, mono) = (time.time(), time.monotonic())
 window = dict(started_unix=now, started_monotonic=mono, normal_end_unix=now + 4200, absolute_deadline_unix=now + 5400, hard_stop_monotonic=mono + 5400, boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())
 if now > 1795993200:
  raise ValueError('V2302_MONDAY_NEW_ORIGINAL_CUTOFF')
 pid = os.getpid()
 save(O / 'PILOT_ONCE_CLAIM.json', dict(pid=pid, start_ticks=Path('/proc/self/stat').read_text().split(') ', 1)[1].split()[19], boot_id=window['boot_id'], created_unix=now, attempts=1))
 save(O / 'PILOT_WINDOW.json', window)
 save(O / 'PILOT_ADMISSION.json', dict(scope='V2302_REAL_PSF_CAPABILITY', models_authorized=True, runtime_exec_binding_admitted=True, assignment=task, source_freeze_sha256=sha(S / 'SOURCE_FREEZE.json'), qualification_sha256=sha(qp), ready_receipt_sha256=sha(rp)))
 save(O / 'APPROVAL.json', dict(models_authorized=True, absolute_deadline_unix=window['absolute_deadline_unix'], allowed_task_ids=[task['task_id']]))
 from experiments.v2302_integrated_psf_capability.assembly import namespace
 cmd = namespace(R, HERE / 'entry.py', O / 'actual')
 env = dict(os.environ, PHASE_FILTER_METHOD='PSF', PHASE_REPO=str(R))
 child = subprocess.Popen(['taskset', '-c', '2', 'nice', '-n', '19', *cmd], cwd=R, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
 save(O / 'OWNED_CHILD.json', dict(pid=child.pid, start_ticks=Path('/proc', str(child.pid), 'stat').read_text().split(') ', 1)[1].split()[19], boot_id=window['boot_id']))
 selector = selectors.DefaultSelector()
 selector.register(child.stdout, selectors.EVENT_READ)
 total = 0
 try:
  with (O / 'OWNER_CONSOLE.bin').open('xb') as log:
   while selector.get_map():
    if time.monotonic() > window['hard_stop_monotonic'] + 5:
     raise TimeoutError('FINITE_OWNER_DEADLINE')
    for (key, _) in selector.select(0.25):
     data = os.read(key.fileobj.fileno(), 16384)
     if not data:
      selector.unregister(key.fileobj)
      continue
     total += len(data)
     if total > 4194304:
      raise ValueError('CONSOLE_CAP')
     log.write(data)
     log.flush()
  child.wait(timeout=5)
 finally:
  if child.poll() is None:
   child.terminate()
   try:
    child.wait(timeout=5)
   except subprocess.TimeoutExpired:
    child.kill()
    child.wait(timeout=5)
  selector.close()
 save(O / 'OWNER_EXIT.json', dict(closed=True, returncode=child.returncode, console_bytes=total, formal_tasks=0))
 return child.returncode
if __name__ == '__main__':
 raise SystemExit(main())
