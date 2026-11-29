import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
import time
R = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BASE = R / 'experiments/v2271_joined_initializer_recording_driver'
sys.path[:0] = [str(HERE), str(BASE), str(R)]

import signal,subprocess
S=R/'runs/v2302_integrated_psf_capability'
O=S/'assignments/PSF/psf_500_normal_complete_stop'
from experiments.v2302_integrated_psf_capability.capacity import inherit
K='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
LOCKS=('runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock')
def read(p):return inherit(p,json.loads(p.read_bytes()))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def source_ok(files):return all(sha(R/n)==h for n,h in files.items())
def quiesce(child):
 for sig in (signal.SIGTERM,signal.SIGKILL):
  try:os.killpg(child.pid,sig)
  except ProcessLookupError:break
  try:child.wait(timeout=5)
  except subprocess.TimeoutExpired:pass
 child.wait(timeout=5)
 try:os.killpg(child.pid,0)
 except ProcessLookupError:return True
 return False

def main():
 import context
 if os.sched_getaffinity(0) != {2} or Path(context.__file__).resolve() != HERE / 'context.py':
  raise ValueError('V2302_EXACT_CPU2_CONTEXT_REQUIRED')
 (authority, window, source) = context.admission(context.read(context.O / 'PILOT_TASK.json'))
 locks = []
 lease = None
 try:
  for name in ('runs/v648_static_unknown/execution.lock', 'runs/v1643_formal_parent_metadata/OWNER.lock'):
   stream = (R / name).open()
   fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
   locks.append(stream)
  context.GLOBAL_LOCK_FDS = tuple((stream.fileno() for stream in locks))
  if hashlib.sha256((R / 'REVIEW_PENDING').read_bytes()).hexdigest() != '4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66':
   raise ValueError('V2302_REVIEW_BYTES_CHANGED')
  from experiments.v2302_integrated_psf_capability.guard import install, check_external
  check_external(context, source)
  sys.path.insert(0, str(R / 'runs/v1491_priest_dependency_target/site'))
  import numpy
  import mujoco
  from scipy.optimize import minimize
  lease = install(context, authority, window, source)
  import cpu_policy
  cpu_policy.install()
  driver = context.load('V2302_full_recording_driver', BASE / 'driver.py')
  result = driver.run()
  print(json.dumps(dict(scope='V2302_PSF_500_CAPABILITY_NOT_FORMAL', passed=bool(result['passed']), actual=result.get('new_actual_native'), replay=result.get('own_replay_native'), independent_audit=result.get('independent_audit'), whole_navigation_passed=False, formal_tasks=0), default=str), flush=True)
  return 0 if result['passed'] else 1
 finally:
  if lease is not None and lease.active:
   lease.restore()
   context.ACTIVE_EXEC_GUARD = None
  context.GLOBAL_LOCK_FDS = ()
  for stream in reversed(locks):
   stream.close()
if __name__ == '__main__':
 raise SystemExit(main())

def source_path(path):
 p = Path(path).absolute()
 if '..' in p.parts or not p.is_relative_to(R):
  raise ValueError('SOURCE_PATH_OUTSIDE_PHASE')
 for q in (p, *p.parents):
  if q == R.parent:
   break
  if q.is_symlink():
   base = R / 'runs/v2302_integrated_psf_capability'
   a = base / 'SOURCE_ALIASES.json'
   raw = a.read_bytes()
   frozen = json.loads((base / 'SOURCE_FREEZE.json').read_bytes())
   if hashlib.sha256(raw).hexdigest() != frozen['files'][str(a.relative_to(R))]:
    raise ValueError('SOURCE_ALIAS_MAP_SHA')
   row = json.loads(raw)[str(q.relative_to(R))]
   target = q.resolve()
   if os.readlink(q) != row['link'] or target != R / row['target'] or (not target.is_relative_to(R)) or (hashlib.sha256(target.read_bytes()).hexdigest() != row['sha256']):
    raise ValueError('SOURCE_ALIAS_CHANGED')
 return p
