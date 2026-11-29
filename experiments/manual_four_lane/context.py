import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import time
import types
R = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
C = R / 'experiments/v2271_joined_initializer_recording_driver'
OLD = R / 'experiments/v1281_partial_reconnection_fixed24'
SOURCE = STUDY = R / 'runs/manual_four_lane_production'
METHOD = os.environ.get('PHASE_FILTER_METHOD', '')
TASK_ID = os.environ.get('PHASE_TASK_ID', 'common_01')
LANES = {'PSF': 0, 'PCBF': 1, 'SCCR': 2, 'PRIEST': 3}
if METHOD not in LANES or not re.fullmatch('common_(0[1-9]|1[0-2])', TASK_ID):
 raise ValueError('NEW_REGISTERED_METHOD_AND_TASK_REQUIRED')
O = SOURCE / 'assignments' / METHOD / TASK_ID
METHOD_SOURCE = SOURCE / 'methods' / METHOD
RID = TASK_ID
PRODUCTION_QUALIFIED = False
ACTIVE_EXEC_GUARD = None
GLOBAL_LOCK_FDS = ()
GATES = {'complete_capture_lifecycle', 'worst_case_capacity', 'model_initializer', 'full_runtime_source_closure', 'original_replay', 'independent_auditor'}
_source_cache = None

def digest(s):
 return hashlib.sha256(json.dumps(s, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()

def raw_sha(E):
 return hashlib.sha256(E).hexdigest()

def safe_path(x):
 p = Path(x).absolute()
 if '..' in p.parts or not p.is_relative_to(R):
  raise ValueError('SOURCE_OUTSIDE_CANONICAL_PHASE')
 for q in (p, *p.parents):
  if q == R.parent:
   break
  if q.is_symlink():
   a = SOURCE / 'SOURCE_ALIASES.json'
   b = a.read_bytes()
   f = json.loads((SOURCE / 'SOURCE_FREEZE.json').read_bytes())
   if f['files'].get(str(a.relative_to(R))) != raw_sha(b):
    raise ValueError('FROZEN_ALIAS_INDEX_SHA')
   F = json.loads(b)[str(q.relative_to(R))]
   k = q.resolve()
   if not k.is_relative_to(R) or not k.is_file() or os.readlink(q) != F['link'] or (str(k.relative_to(R)) != F['target']) or (raw_sha(k.read_bytes()) != F['sha256']):
    raise ValueError('SOURCE_ALIAS_CHANGED')
 return p

def sha(x):
 return raw_sha(safe_path(x).read_bytes())

def metadata():
 v = 'manual_original_metadata_pack'
 if v not in sys.modules:
  load(v, C / 'metadata_pack.py')
 return sys.modules[v]

def read(x):
 p = safe_path(x)
 E = metadata().read_bytes(p) if p.stat().st_size == 0 and p.suffix == '.json' else p.read_bytes()
 from experiments.v2302_integrated_psf_capability.capacity import inherit
 return inherit(p, json.loads(E))

def frozen(x, m):
 p = safe_path(x)
 if m.get(str(p.relative_to(R))) != sha(p):
  raise ValueError('UNFROZEN_PRODUCTION_INPUT')
 return read(p)

def put(x, s):
 p = safe_path(x)
 if not p.is_relative_to(O):
  raise ValueError('NEW_OWNER_OUTPUT_SCOPE')
 E = (json.dumps(s, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
 if len(E) > 1048576:
  raise ValueError('OWNER_METADATA_MAXIMUM')
 G = p.with_suffix(p.suffix + '.tmp')
 with G.open('wb') as f:
  f.write(E)
  f.flush()
  os.fsync(f.fileno())
 G.replace(p)

def remaining(l):
 if l['boot_id'] != Path('/proc/sys/kernel/random/boot_id').read_text().strip():
  raise ValueError('ORIGINAL_WINDOW_BOOT_CHANGED')
 return min(l['absolute_deadline_unix'] - time.time(), l['hard_stop_monotonic'] - time.monotonic())

def source_prerequisites():
 c = (SOURCE / 'SOURCE_FREEZE.json').read_bytes()
 t = read(SOURCE / 'SOURCE_FREEZE.json')
 y = (METHOD_SOURCE / 'SOURCE_QUALIFICATION.json').read_bytes()
 q = json.loads(y)
 z = (METHOD_SOURCE / 'REMOTE_READY_RECEIPT.json').read_bytes()
 r = json.loads(z)
 if t.get('scope') != 'MANUAL_FOUR_LANE_COMPLETE_SOURCE' or METHOD not in t.get('methods', []) or q.get('scope') != 'MANUAL_FOUR_LANE_ACTUAL_SCIENTIFIC_PREREQUISITES' or (q.get('passed') is not True) or (q.get('synthetic_only') is not False) or (q.get('method') != METHOD) or (r.get('method') != METHOD) or (q.get('core_sha256') != raw_sha(c)) or (q.get('scientific_source_sha256') != t['scientific_source_sha256']) or (set(q.get('gates', {})) != GATES):
  raise ValueError('FRESH_ACTUAL_PRODUCTION_PREREQUISITES_MISSING')
 for (u, F) in q['gates'].items():
  if F.get('passed') is not True or F.get('synthetic_only') is not False or F.get('method') != METHOD or (F.get('gate_kind') != u) or (F.get('actual_source_sha256') != t['scientific_source_sha256']) or (t['files'].get(F.get('evidence_path')) != F.get('evidence_sha256')) or (sha(R / F['evidence_path']) != F['evidence_sha256']):
   raise ValueError('UNQUALIFIED_PRODUCTION_GATE:' + u)
 e = q['remote_source_recovery']
 if e.get('core_sha256') != raw_sha(c) or e.get('method') != METHOD or e.get('all_actual_remote_block_member_whole_index_SHA') is not True or (not e.get('actual_remote_git_blob_bytes')) or (not e.get('commit')) or (not e.get('release_id')) or (r.get('qualification_sha256') != raw_sha(y)) or (r.get('actual_remote_asset_bytes_sha256') != raw_sha(y)) or (r.get('actual_remote_asset_size') != len(y)) or (r.get('core_sha256') != raw_sha(c)) or (r.get('release_id') != e['release_id']) or (not r.get('asset_id')) or (not r.get('actual_read_unix')):
  raise ValueError('FRESH_SOURCE_OR_LATE_GATE_ACTUAL_RECOVERY_MISSING')
 return (t, q, r)

def registered_task(B):
 g = read(R / 'runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json')
 d = next((F['task'] for F in g['tasks'] if F['task']['task_id'] == TASK_ID))
 for (D, s) in d.items():
  if D not in {'run_id', 'run_root', 'output'} and B.get(D) != s:
   raise ValueError('REGISTERED_SCIENTIFIC_TASK_CHANGED:' + D)
 if B.get('method') != METHOD or B.get('run_root') != str(O) or B.get('output') != str(O / 'actual') or (B.get('native_limit') != 60000) or (B.get('stop_native') != 2200):
  raise ValueError('NEW_TASK_OWNERSHIP_OR_ORIGINAL_LIMITS')

def binding(*, purpose='normal'):
 B = read(O / 'PILOT_TASK.json')
 registered_task(B)
 a = read(O / 'PILOT_ADMISSION.json')
 w = read(O / 'PILOT_WINDOW.json')
 (t, q, r) = source_prerequisites()
 if a.get('scope') != 'MANUAL_FOUR_LANE_SCIENTIFIC_RUN' or a.get('models_authorized') is not True or a.get('runtime_exec_binding_admitted') is not True or (a.get('assignment') != B) or (a.get('source_freeze_sha256') != sha(SOURCE / 'SOURCE_FREEZE.json')) or (a.get('qualification_sha256') != sha(METHOD_SOURCE / 'SOURCE_QUALIFICATION.json')) or (a.get('ready_receipt_sha256') != sha(METHOD_SOURCE / 'REMOTE_READY_RECEIPT.json')) or (not (O / 'PILOT_ONCE_CLAIM.json').is_file()):
  raise ValueError('NEW_ONCE_SOURCE_OR_BOUNDED_OWNER_NOT_ADMITTED')
 from experiments.manual_four_lane.admission_clock import require_window
 require_window(w, purpose=purpose)
 return (a, w, t['files'])

def admission(B, *, purpose='normal'):
 if os.sched_getaffinity(0) != {LANES[METHOD]} or os.environ.get('PHASE_REPO') != str(R):
  raise ValueError('REAL_ASSIGNED_ORIGINAL_OWNER_CPU')
 s = binding(purpose=purpose)
 if s[0]['assignment'] != B:
  raise ValueError('FOREIGN_ASSIGNMENT')
 return s

def native_authority():
 s = binding()
 if os.sched_getaffinity(0) != {LANES[METHOD]}:
  raise ValueError('READONLY_PEER_ASSIGNED_CPU')
 o = ('PILOT_TASK.json', 'PILOT_ADMISSION.json', 'PILOT_WINDOW.json', 'PILOT_ONCE_CLAIM.json')
 if os.environ.get('PHASE_OWNER_PEER_DIGEST') != digest({n: sha(O / n) for n in o}):
  raise ValueError('NEW_PEER_OWNER_BINDING_CHANGED')
 if any((sha(R / n) != h for (n, h) in s[2].items())):
  raise ValueError('READONLY_PEER_FULL_SOURCE_CHANGED_BEFORE_NUMERICAL_IMPORTS')
 return (s[0], s[2])

def derived(x):
 from experiments.manual_four_lane.production_source import bodies
 i = bodies(METHOD)
 return i.get(Path(x).absolute())

def load(v, x):
 p = safe_path(x)
 if ACTIVE_EXEC_GUARD is not None:
  ACTIVE_EXEC_GUARD.pinned(p)
 E = derived(p) if ACTIVE_EXEC_GUARD is not None else None
 if E is None:
  A = importlib.util.spec_from_file_location(v, p)
  j = importlib.util.module_from_spec(A)
  sys.modules[v] = j
  A.loader.exec_module(j)
  return j
 j = types.ModuleType(v)
 j.__file__ = str(p)
 sys.modules[v] = j
 exec(compile(E, str(p), 'exec', dont_inherit=True), vars(j))
 return j
