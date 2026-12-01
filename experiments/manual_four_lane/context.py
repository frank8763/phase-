import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import time
import types
R=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
C=R/'experiments/v2271_joined_initializer_recording_driver'
OLD=R/'experiments/v1281_partial_reconnection_fixed24'
def production_root():
 selected=os.environ.get('PHASE_UNIFIED_PSF_ROOT','')
 roots={'':'manual_four_lane_production','wire':'manual_four_lane_production_wire',
        'batch-dec01':'manual_dec01_four_lane','batch-sccr':'manual_dec01_sccr','batch-repaired':'manual_dec01_repaired_four',
        'batch-sensor-owner':'manual_dec01_sensor_owner','batch-online-filters':'manual_dec01_online_filters','batch-unified-filters':'manual_dec01_unified_filters','batch-progress-filters':'manual_dec01_progress_filters',
        'batch-native-filters':'manual_dec01_native_filters',
        'batch-morning-filters':'manual_dec01_morning_filters',
        'batch-morning-approval-filters':'manual_dec01_morning_approval_filters'}
 from experiments.manual_four_lane_batch.production_capacity import REMAINING_SOURCES
 roots.update({'batch-'+key:value for key,value in REMAINING_SOURCES.items()})
 if selected not in roots:
  raise ValueError('UNKNOWN_PHASE_PRODUCTION_ROOT')
 return R/'runs'/roots[selected]
SOURCE=STUDY=production_root()
METHOD=os.environ.get('PHASE_FILTER_METHOD','')
TASK_ID=os.environ.get('PHASE_TASK_ID','common_01')
LANES={'PSF':0,'PCBF':1,'SCCR':2,'PRIEST':3}
from experiments.manual_dec01_memory import night
if METHOD not in LANES or not (re.fullmatch('common_(0[1-9]|1[0-2])',TASK_ID)
                               or (TASK_ID in night.IDS and SOURCE.name==night.ROOTS[METHOD])):
 raise ValueError('NEW_REGISTERED_METHOD_AND_TASK_REQUIRED')
O=SOURCE/'assignments'/METHOD/TASK_ID
DEPARTURE_QUALIFICATION=os.environ.get('PHASE_PRIEST_DEPARTURE_QUALIFICATION')=='1'
if DEPARTURE_QUALIFICATION:
 from experiments.manual_dec01_remaining.priest_departure import qualification, SOURCE_NAMES
 if SOURCE.name not in SOURCE_NAMES or (METHOD,TASK_ID)!=('PRIEST',qualification(SOURCE.name)[0]):
  raise ValueError('PRIEST_DEPARTURE_QUALIFICATION_SCOPE')
 O=SOURCE/'departure_qualification'/METHOD/TASK_ID
METHOD_SOURCE=SOURCE/'methods'/METHOD
RID=TASK_ID
PRODUCTION_QUALIFIED=False
CAPTURE_LAYOUT='legacy'
ACTIVE_EXEC_GUARD=None
BATCH_ACCESS=None
PROGRESS_ACCESS=None
GLOBAL_LOCK_FDS=()
GATES={'complete_capture_lifecycle','worst_case_capacity','model_initializer','full_runtime_source_closure','original_replay','independent_auditor'}
_source_cache=None
def frozen_core():
 global _source_cache
 raw=(SOURCE/'SOURCE_FREEZE.json').read_bytes()
 core=json.loads(raw)
 if core.get('index_format')!='sha256_bound_gzip':
  return raw,core
 index=SOURCE/'FROZEN_SOURCE_INPUTS.json.gz'
 expected=core['snapshot_sha256']
 if raw_sha(index.read_bytes())!=expected:
  raise ValueError('PRODUCTION_COMPACT_INDEX_CHANGED')
 if _source_cache is None or _source_cache[0]!=(SOURCE,expected):
  from experiments.manual_four_lane.source_snapshot import load_snapshot
  _source_cache=((SOURCE,expected),load_snapshot(index))
 snap=_source_cache[1]
 if snap['scientific_source_sha256']!=core['scientific_source_sha256']:
  raise ValueError('PRODUCTION_SCIENTIFIC_SOURCE_IDENTITY_CHANGED')
 return raw,dict(core,files=snap['files'],aliases=snap['aliases'])
def digest(value):
 return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def raw_sha(raw):
 return hashlib.sha256(raw).hexdigest()
def safe_path(path):
 p=Path(path).absolute()
 if'..'in p.parts or not p.is_relative_to(R):
  raise ValueError('SOURCE_OUTSIDE_CANONICAL_PHASE')
 for q in(p,*p.parents):
  if q==R.parent:
   break
  if q.is_symlink():
   _,f=frozen_core()
   if f.get('index_format')=='sha256_bound_gzip':
    row=f['aliases'][str(q.relative_to(R))]
   else:
    a=SOURCE/'SOURCE_ALIASES.json'
    b=a.read_bytes()
    if f['files'].get(str(a.relative_to(R)))!=raw_sha(b):
     raise ValueError('FROZEN_ALIAS_INDEX_SHA')
    row=json.loads(b)[str(q.relative_to(R))]
   target=q.resolve()
   if not target.is_relative_to(R)or not target.is_file()or os.readlink(q)!=row['link']or(str(target.relative_to(R))!=row['target'])or(raw_sha(target.read_bytes())!=row['sha256']):
    raise ValueError('SOURCE_ALIAS_CHANGED')
 return p
def sha(path):
 if PROGRESS_ACCESS is not None:
  raw=PROGRESS_ACCESS.latest_progress(Path(path).absolute())
  if raw is not None:return raw_sha(raw)
 if BATCH_ACCESS is not None and BATCH_ACCESS.eligible(path):
  return BATCH_ACCESS.sha(path)
 return raw_sha(safe_path(path).read_bytes())
def metadata():
 name='manual_original_metadata_pack'
 if name not in sys.modules:
  load(name,C/'metadata_pack.py')
 return sys.modules[name]
def read(path):
 if PROGRESS_ACCESS is not None:
  raw=PROGRESS_ACCESS.latest_progress(Path(path).absolute())
  if raw is not None:return json.loads(raw)
 if BATCH_ACCESS is not None and BATCH_ACCESS.eligible(path):
  return BATCH_ACCESS.read_json(path)
 p=safe_path(path)
 raw=metadata().read_bytes(p)if p.stat().st_size==0 and p.suffix=='.json'else p.read_bytes()
 from experiments.v2302_integrated_psf_capability.capacity import inherit
 return inherit(p,json.loads(raw))
def frozen(path,files):
 p=safe_path(path)
 if files.get(str(p.relative_to(R)))!=sha(p):
  raise ValueError('UNFROZEN_PRODUCTION_INPUT')
 return read(p)
def put(path,value):
 p=safe_path(path)
 if not p.is_relative_to(O):
  raise ValueError('NEW_OWNER_OUTPUT_SCOPE')
 raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
 if len(raw)>1048576:
  raise ValueError('OWNER_METADATA_MAXIMUM')
 tmp=p.with_suffix(p.suffix+'.tmp')
 with tmp.open('wb')as f:
  f.write(raw)
  f.flush()
  os.fsync(f.fileno())
 tmp.replace(p)
def remaining(window):
 if window['boot_id']!=Path('/proc/sys/kernel/random/boot_id').read_text().strip():
  raise ValueError('ORIGINAL_WINDOW_BOOT_CHANGED')
 return min(window['absolute_deadline_unix']-time.time(),window['hard_stop_monotonic']-time.monotonic())
def source_prerequisites():
 global CAPTURE_LAYOUT
 core_raw,core=frozen_core()
 qraw=(METHOD_SOURCE/'SOURCE_QUALIFICATION.json').read_bytes()
 q=json.loads(qraw)
 rraw=(METHOD_SOURCE/'REMOTE_READY_RECEIPT.json').read_bytes()
 r=json.loads(rraw)
 if core.get('scope')!='MANUAL_FOUR_LANE_COMPLETE_SOURCE'or METHOD not in core.get('methods',[])or q.get('scope')!='MANUAL_FOUR_LANE_ACTUAL_SCIENTIFIC_PREREQUISITES'or(q.get('passed')is not True)or(q.get('synthetic_only')is not False)or(q.get('method')!=METHOD)or(r.get('method')!=METHOD)or(q.get('core_sha256')!=raw_sha(core_raw))or(q.get('scientific_source_sha256')!=core['scientific_source_sha256'])or(set(q.get('gates',{}))!=GATES):
  raise ValueError('FRESH_ACTUAL_PRODUCTION_PREREQUISITES_MISSING')
 for(kind,row)in q['gates'].items():
  evidence=R/row['evidence_path']
  if core.get('index_format')=='sha256_bound_gzip':
   allowed={SOURCE/'qualification'/METHOD/'actual'/'RESULT.json',SOURCE/'online_qualification'/METHOD/'actual'/'RESULT.json'}
   if kind=='worst_case_capacity':
    allowed.add(SOURCE/'methods'/METHOD/'CAPACITY_CERTIFICATE.json')
   evidence_bound=evidence in allowed and r.get('evidence_sha256',{}).get(row['evidence_path'])==row.get('evidence_sha256')
  else:
   evidence_bound=core['files'].get(row.get('evidence_path'))==row.get('evidence_sha256')
  if row.get('passed')is not True or row.get('synthetic_only')is not False or row.get('method')!=METHOD or(row.get('gate_kind')!=kind)or(row.get('actual_source_sha256')!=core['scientific_source_sha256'])or not evidence_bound or sha(evidence)!=row['evidence_sha256']:
   raise ValueError('UNQUALIFIED_PRODUCTION_GATE:'+kind)
 recovery=q['remote_source_recovery']
 source_release=r.get('release_id')
 if core.get('index_format')=='sha256_bound_gzip':
  actual=read(SOURCE/'ACTUAL_INPUT_RECOVERY.json')
  if (actual.get('snapshot_sha256')!=core['snapshot_sha256'] or actual.get('commit')!=recovery.get('commit')
      or actual.get('release_id')!=recovery.get('release_id') or not r.get('release_id')
      or actual.get('every_actual_remote_block_member_whole_index_SHA') is not True
      or r.get('actual_qualification_archive_verified') is not True):
   raise ValueError('EXACT_PRODUCTION_SOURCE_AND_QUALIFICATION_RECOVERY_REQUIRED')
  source_release=r.get('source_release_id')
 if recovery.get('core_sha256')!=raw_sha(core_raw)or recovery.get('method')!=METHOD or recovery.get('all_actual_remote_block_member_whole_index_SHA')is not True or(not recovery.get('actual_remote_git_blob_bytes'))or(not recovery.get('commit'))or(not recovery.get('release_id'))or(r.get('qualification_sha256')!=raw_sha(qraw))or(r.get('actual_remote_asset_bytes_sha256')!=raw_sha(qraw))or(r.get('actual_remote_asset_size')!=len(qraw))or(r.get('core_sha256')!=raw_sha(core_raw))or(source_release!=recovery['release_id'])or(not r.get('asset_id'))or(not r.get('actual_read_unix')):
  raise ValueError('FRESH_SOURCE_OR_LATE_GATE_ACTUAL_RECOVERY_MISSING')
 layout=core.get('capture_layout','legacy')
 if layout not in {'legacy','PHREC1','PHREC1_BATCH'} or q.get('capture_layout','legacy')!=layout or r.get('capture_layout','legacy')!=layout:
  raise ValueError('FROZEN_QUALIFICATION_AND_READY_RECORD_LAYOUT_MISMATCH')
 if ACTIVE_EXEC_GUARD is not None and CAPTURE_LAYOUT!=layout:
  raise ValueError('ACTIVE_CAPTURE_LAYOUT_CHANGED')
 CAPTURE_LAYOUT=layout
 return(core,q,r)
def registered_task(task):
 registry=read(night.task_registry(SOURCE,TASK_ID))
 original=next((row['task']for row in registry['tasks']if row['task']['task_id']==TASK_ID))
 for(key,value)in original.items():
  if key not in{'run_id','run_root','output'}and task.get(key)!=value:
   raise ValueError('REGISTERED_SCIENTIFIC_TASK_CHANGED:'+key)
 if task.get('method')!=METHOD or task.get('run_root')!=str(O)or task.get('output')!=str(O/'actual')or(task.get('native_limit')!=60000)or(task.get('stop_native')!=2200):
  raise ValueError('NEW_TASK_OWNERSHIP_OR_ORIGINAL_LIMITS')
def binding(*,purpose='normal'):
 task=read(O/'PILOT_TASK.json')
 registered_task(task)
 a=read(O/'PILOT_ADMISSION.json')
 w=read(O/'PILOT_WINDOW.json')
 (core,q,r)=source_prerequisites()
 if a.get('scope')!='MANUAL_FOUR_LANE_SCIENTIFIC_RUN'or a.get('models_authorized')is not True or a.get('runtime_exec_binding_admitted')is not True or(a.get('assignment')!=task)or(a.get('source_freeze_sha256')!=sha(SOURCE/'SOURCE_FREEZE.json'))or(a.get('qualification_sha256')!=sha(METHOD_SOURCE/'SOURCE_QUALIFICATION.json'))or(a.get('ready_receipt_sha256')!=sha(METHOD_SOURCE/'REMOTE_READY_RECEIPT.json'))or(not(O/'PILOT_ONCE_CLAIM.json').is_file()):
  raise ValueError('NEW_ONCE_SOURCE_OR_BOUNDED_OWNER_NOT_ADMITTED')
 from experiments.manual_four_lane.admission_clock import require_window
 require_window(w,purpose=purpose)
 return(a,w,core['files'])
def admission(task,*,purpose='normal'):
 if os.sched_getaffinity(0)!={LANES[METHOD]}or os.environ.get('PHASE_REPO')!=str(R):
  raise ValueError('REAL_ASSIGNED_ORIGINAL_OWNER_CPU')
 value=binding(purpose=purpose)
 if value[0]['assignment']!=task:
  raise ValueError('FOREIGN_ASSIGNMENT')
 return value
def native_authority():
 value=binding()
 if os.sched_getaffinity(0)!={LANES[METHOD]}:
  raise ValueError('READONLY_PEER_ASSIGNED_CPU')
 names=('PILOT_TASK.json','PILOT_ADMISSION.json','PILOT_WINDOW.json','PILOT_ONCE_CLAIM.json')
 if os.environ.get('PHASE_OWNER_PEER_DIGEST')!=digest({n:sha(O/n)for n in names}):
  raise ValueError('NEW_PEER_OWNER_BINDING_CHANGED')
 if any((sha(R/n)!=h for(n,h)in value[2].items())):
  raise ValueError('READONLY_PEER_FULL_SOURCE_CHANGED_BEFORE_NUMERICAL_IMPORTS')
 return(value[0],value[2])
def derived(path):
 from experiments.manual_four_lane.production_source import select_bodies
 selected=select_bodies(METHOD,CAPTURE_LAYOUT,native_prediction_selected())
 return selected.get(Path(path).absolute())
def native_prediction_selected():
 from experiments.manual_four_lane_batch.native_response import SOURCE_ROOT
 from experiments.manual_four_lane_batch.production_capacity import CAPACITY_ROOTS, REMAINING_METHODS
 if REMAINING_METHODS.get(SOURCE.name)==METHOD:
  _,core=frozen_core()
  return core.get('complete_record_capacity') is True and core.get('native_prediction_evidence') is True
 return SOURCE.name in {SOURCE_ROOT,*CAPACITY_ROOTS} and METHOD in {'PSF','PCBF'}
def load(name,path):
 p=safe_path(path)
 if ACTIVE_EXEC_GUARD is not None:
  ACTIVE_EXEC_GUARD.pinned(p)
 raw=derived(p)if ACTIVE_EXEC_GUARD is not None else None
 if raw is None:
  spec=importlib.util.spec_from_file_location(name,p)
  module=importlib.util.module_from_spec(spec)
  sys.modules[name]=module
  spec.loader.exec_module(module)
  return module
 module=types.ModuleType(name)
 module.__file__=str(p)
 module.batch_records=BATCH_ACCESS
 sys.modules[name]=module
 exec(compile(raw,str(p),'exec',dont_inherit=True),vars(module))
 return module
