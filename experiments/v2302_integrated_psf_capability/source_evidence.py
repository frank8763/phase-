import hashlib
import json
import os
from pathlib import Path
import sys
R = Path(__file__).resolve().parents[2]
D = Path(__file__).resolve().parent
S = R / 'runs/v2302_integrated_psf_capability'
K = '4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'

def sha(raw):
 return hashlib.sha256(raw).hexdigest()

def encoded(value):
 return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()

def inherited():
 from experiments.v2302_integrated_psf_capability.capacity import inherit
 path = R / 'runs/v2151_psf_wrapper_identity_binding/SOURCE_FREEZE.json'
 raw = path.read_bytes()
 if sha(raw) != 'aa445b8aa20dd95358437c512970a0f079ff031711146cf369571b9c3a40c90a':
  raise ValueError('INHERITED_SOURCE_MANIFEST_CHANGED')
 return (path, raw, inherit(path, json.loads(raw))['files'])

def alias_map(files):
 rows = {}
 for name in files:
  p = R / name
  for q in (p, *p.parents):
   if q == R.parent:
    break
   if q.is_symlink():
    target = q.resolve()
    if not target.is_relative_to(R) or not target.is_file():
     raise ValueError('ONLY_PHASE_REGULAR_FILE_ALIASES')
    key = str(q.relative_to(R))
    row = dict(link=os.readlink(q), target=str(target.relative_to(R)), sha256=sha(target.read_bytes()))
    if key in rows and rows[key] != row:
     raise ValueError('ALIAS_RACE')
    rows[key] = row
 return rows

def core(external, evidence=None, inputs=None):
 (parent, raw, old) = inherited()
 deps = dependency_files()
 for (n, h) in deps.items():
  if n in old and old[n] != h:
   raise ValueError('INHERITED_DEPENDENCY_CHANGED:' + n)
 own = dict({n:h for n,h in deps.items() if n not in old}, **{str(p.relative_to(R)): sha(p.read_bytes()) for p in sorted(D.iterdir()) if p.is_file() and (not p.is_symlink())})
 for (n, b) in (inputs or {}).items():
  if not (R / n).is_relative_to(S) or '..' in Path(n).parts or Path(n).name in {'SOURCE_FREEZE.json', 'SOURCE_QUALIFICATION.json', 'REMOTE_READY_RECEIPT.json'}:
   raise ValueError('INPUT_SCOPE')
  own[n] = sha(b)
 aliases = alias_map(dict(old, **own))
 alias_path = str((S / 'SOURCE_ALIASES.json').relative_to(R))
 external_path = str((S / 'EXTERNAL_BINDING.json').relative_to(R))
 auxiliary = {alias_path: encoded(aliases), external_path: encoded(external)}
 identity = sha(encoded(dict(parent_sha256=sha(raw), files=own, aliases_sha256=sha(encoded(aliases)), external_sha256=sha(encoded(external)))))
 for (n, b) in (evidence or {}).items():
  if not (R / n).is_relative_to(S) or Path(n).name in {'SOURCE_FREEZE.json', 'SOURCE_QUALIFICATION.json', 'REMOTE_READY_RECEIPT.json'}:
   raise ValueError('GATE_EVIDENCE_SCOPE')
  auxiliary[n] = b
 own.update({n: sha(b) for (n, b) in auxiliary.items()})
 if any((Path(n).name in {'SOURCE_QUALIFICATION.json', 'REMOTE_READY_RECEIPT.json'} for n in own)):
  raise ValueError('SELF_REFERENTIAL_CORE')
 freeze = dict(scope='V2302_IMMUTABLE_CORE_NOT_ADMISSION', inherit_freeze_path=str(parent.relative_to(R)), inherit_freeze_sha256=sha(raw), files=own, scientific_source_sha256=identity)
 return dict(freeze=encoded(freeze), auxiliary=auxiliary, merged_files=dict(old, **own), aliases=aliases)

def late_qualification(core_raw, scientific_sha, gates, recovery):
 expected = {'complete_capture_lifecycle', 'worst_case_capacity', 'model_initializer', 'full_runtime_source_closure', 'original_replay', 'independent_auditor'}
 if set(gates) != expected:
  raise ValueError('SIX_PRE_RECOVERY_GATES_REQUIRED')
 for (kind, row) in gates.items():
  if row.get('passed') is not True or row.get('gate_kind') != kind or row.get('synthetic_only') is not False or (row.get('actual_source_sha256') != scientific_sha) or (not row.get('evidence_path')) or (not row.get('evidence_sha256')):
   raise ValueError('REAL_GATE_UNQUALIFIED:' + kind)
 if recovery.get('core_sha256') != sha(core_raw) or recovery.get('all_actual_remote_block_member_whole_index_SHA') is not True or (not recovery.get('actual_remote_git_blob_bytes')) or (not recovery.get('commit')) or (not recovery.get('release_id')):
  raise ValueError('ACTUAL_CORE_RECOVERY_REQUIRED')
 return encoded(dict(scope='V2302_COMPLETE_ORIGINAL_CAPABILITY_PREREQUISITES', passed=True, scientific_source_sha256=scientific_sha, core_sha256=sha(core_raw), gates=gates, remote_source_recovery=recovery))

def verify_late(qualification_raw, receipt_raw, core_raw, scientific_sha):
 q = json.loads(qualification_raw)
 r = json.loads(receipt_raw)
 if q.get('scope') != 'V2302_COMPLETE_ORIGINAL_CAPABILITY_PREREQUISITES' or q.get('passed') is not True or q.get('scientific_source_sha256') != scientific_sha or (q.get('core_sha256') != sha(core_raw)):
  raise ValueError('LATE_QUALIFICATION_CORE_MISMATCH')
 if r.get('qualification_sha256') != sha(qualification_raw) or r.get('actual_remote_asset_bytes_sha256') != sha(qualification_raw) or r.get('actual_remote_asset_size') != len(qualification_raw) or (r.get('core_sha256') != sha(core_raw)) or (r.get('release_id') != q['remote_source_recovery']['release_id']) or (not r.get('asset_id')) or (not r.get('actual_read_unix')):
  raise ValueError('LATE_PACKET_NOT_ACTUALLY_READ_BACK')
 expected = late_qualification(core_raw, scientific_sha, q['gates'], q['remote_source_recovery'])
 if qualification_raw != expected:
  raise ValueError('LATE_QUALIFICATION_BYTES')
 return q

def dependency_files():
 import ast,re
 pending=list(D.glob('*.py'))+list((R/'experiments/v2271_joined_initializer_recording_driver').glob('*.py'))
 folders={D,R/'experiments/v2271_joined_initializer_recording_driver'}
 names=set()
 files={}
 registered=inherited()[2]
 queued=set()
 pairs=set()
 def enqueue(p):
  p=Path(p).absolute()
  if not p.is_relative_to(R)or not p.resolve().is_relative_to(R):raise ValueError('DEP_SCOPE')
  n=str(p.relative_to(R))
  if n in files or n in queued:return
  if p.is_file()and not p.name.startswith(('deliver','recover_transport','resume_remote','finish_transport')):queued.add(n);pending.append(p)
 def resolve():
  for directory in folders:
   for name in names:
    pair=(directory,name)
    if pair in pairs:continue
    pairs.add(pair)
    enqueue(directory/name)
    if name.endswith('.py'):enqueue(directory/name[:-3]/'__init__.py')
 while pending:
  p=pending.pop();n=str(p.relative_to(R))
  if n in files:continue
  if n in registered and p.suffix!='.py':
   files[n]=registered[n];continue
  raw=p.read_bytes()
  if len(raw)>2097152:raise ValueError('DEP_BYTES:'+n)
  files[n]=sha(raw)
  if len(files)>2048:raise ValueError('DEPENDENCY_COUNT_LIMIT')
  if p.suffix!='.py':continue
  changed=False
  for node in ast.walk(ast.parse(raw)):
   modules=[]
   if isinstance(node,ast.ImportFrom)and node.module:modules=[node.module]
   elif isinstance(node,ast.Import):modules=[x.name for x in node.names]
   for name in modules:
    if name.startswith('experiments.'):
     q=R/Path(*name.split('.'))
     if q.with_suffix('.py').is_file():enqueue(q.with_suffix('.py'))
     elif q.is_dir()and q not in folders:folders.add(q);changed=True
    elif '.'not in name:
     fn=name+'.py'
     if fn not in names:names.add(fn);changed=True
   if isinstance(node,ast.Constant)and isinstance(node.value,str):
    value=node.value
    if re.fullmatch(r'experiments/v\d[^ \n]*',value):
     q=R/value
     if q.is_file():enqueue(q)
     elif q.is_dir()and q not in folders:folders.add(q);changed=True
    elif re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*\.py',value)and value not in names:
     names.add(value);changed=True
  if changed:resolve()
 return files

def restored_inputs():
 import gzip
 p = R / 'runs/v2152_weekend_research_program/V2306_IMMUTABLE_INPUT_REFERENCES.json.gz'
 raw = p.read_bytes()
 if sha(raw) != 'ecee454acf31379592565c48974f61f1cbe16e8a69351f9758548a5b3e3614ce':
  raise ValueError('INPUT_PACK_SHA')
 record = json.loads(gzip.decompress(raw))
 recipe = record['recipe_manifest']
 if len(recipe['recipes']) != 11 or recipe['guard_installed'] or recipe['full_runtime_closure_qualified']:
  raise ValueError('RECIPE_FLAGS')
 from experiments.v2302_integrated_psf_capability.package_probe import blueprint
 draft = blueprint()
 o = S / 'assignments/PSF/psf_500_normal_complete_stop'
 data = {str((S / 'DERIVED_CODE_RECIPES.json').relative_to(R)): encoded(recipe), str((o / 'PILOT_TASK.json').relative_to(R)): encoded(draft['task']), str((o / 'LIMITS_DRAFT.json').relative_to(R)): encoded(draft['limits'])}
 for row in record['certificate_input_refs']:
  q = R / row['path']
  if not q.is_relative_to(R) or q.is_symlink() or '..' in q.parts:
   raise ValueError('INPUT_PATH')
  b = q.read_bytes()
  if len(b) != row['bytes'] or sha(b) != row['sha256']:
   raise ValueError('CERT_SHA')
  data[str((S / 'inputs' / row['name']).relative_to(R))] = b
 return data
