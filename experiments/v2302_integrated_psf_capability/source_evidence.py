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

def core(external, evidence=None):
 (parent, raw, old) = inherited()
 deps = dependency_files()
 for (n, h) in deps.items():
  if n in old and old[n] != h:
   raise ValueError('INHERITED_DEPENDENCY_CHANGED:' + n)
 own = dict(deps, **{str(p.relative_to(R)): sha(p.read_bytes()) for p in sorted(D.iterdir()) if p.is_file() and (not p.is_symlink())})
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
 import ast, re
 pending = list(D.glob('*.py')) + [R / 'experiments/v2271_joined_initializer_recording_driver']
 seen = set()
 files = {}

 def add(p):
  p = Path(p).absolute()
  if not p.is_relative_to(R) or not p.resolve().is_relative_to(R):
   raise ValueError('DEPENDENCY_OUTSIDE_PHASE')
  if p.is_dir():
   for q in p.iterdir():
    if q.is_file() and q.suffix in {'.py', '.json', '.gz', '.xml', '.npz', '.cpp', '.h', '.so'} and (not q.name.startswith(('deliver', 'recover_transport', 'resume_remote', 'finish_transport'))):
     pending.append(q)
  elif p.is_file():
   pending.append(p)
 while pending:
  p = pending.pop()
  if p.is_dir():
   key = str(p)
   if key in seen:
    continue
   seen.add(key)
   add(p)
   continue
  n = str(p.relative_to(R))
  if n in files:
   continue
  raw = p.read_bytes()
  if len(raw) > 2097152:
   raise ValueError('DEPENDENCY_FILE_LIMIT')
  files[n] = sha(raw)
  if len(files) > 2048:
   raise ValueError('DEPENDENCY_COUNT_LIMIT')
  if p.suffix != '.py':
   continue
  tree = ast.parse(raw)
  for node in ast.walk(tree):
   modules = []
   if isinstance(node, ast.ImportFrom) and node.module:
    modules = [node.module]
   elif isinstance(node, ast.Import):
    modules = [x.name for x in node.names]
   for name in modules:
    if name.startswith('experiments.'):
     q = R / Path(*name.split('.'))
     if q.with_suffix('.py').is_file():
      add(q.with_suffix('.py'))
     elif q.is_dir():
      add(q)
   if isinstance(node, ast.Constant) and isinstance(node.value, str):
    value = node.value
    if re.fullmatch('experiments/v(?:22|23)\\d[^ \\n]*', value):
     q = R / value
     if q.is_file() or q.is_dir():
      add(q)
 return files

def dependency_review():
 import sys, types
 if os.sched_getaffinity(0) != {0}:
  raise ValueError('DEPENDENCY_REVIEW_CPU0')
 os.environ['PHASE_FILTER_METHOD'] = 'PSF'
 os.environ['PHASE_REPO'] = str(R)
 base = R / 'experiments/v2271_joined_initializer_recording_driver'
 sys.path[:0] = [str(D), str(base), str(R)]
 from experiments.v2302_integrated_psf_capability.guard import ExecGuard
 c = core({})
 p = base / 'driver.py'
 (pin, raw) = ExecGuard.pinned(types.SimpleNamespace(source=c['merged_files']), p)
 if sha(raw) != c['merged_files'][str(p.relative_to(R))]:
  raise ValueError('PIN_NOT_BYTE_BOUND')
 changed = core({'controlled_fingerprint_difference': True})
 if json.loads(c['freeze'])['scientific_source_sha256'] == json.loads(changed['freeze'])['scientific_source_sha256']:
  raise ValueError('UNBOUND_EXTERNAL_ID')
 return dict(scope='V2304_REAL_SOURCE_PIN_CLOSURE_REPAIR', dependencies=dependency_files(), core_delta_files=len(json.loads(c['freeze'])['files']), core_merged_files=len(c['merged_files']), actual_driver_pin_byte_match=True, external_fingerprint_changes_scientific_identity=True, aliases=len(c['aliases']), source_qualification=False, model_authority=False, Source_model_native_replay_scientific_audit=0, formal48=0, limitations=['Static pins only; assignment/recipe/proof data, Python errors and live runtime still unqualified'])
if __name__ == '__main__':
 print(encoded(dependency_review()).decode(), end='')
