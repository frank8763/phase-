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
 aliases = alias_map(old)
 own = {str(p.relative_to(R)): sha(p.read_bytes()) for p in sorted(D.iterdir()) if p.is_file() and (not p.is_symlink())}
 alias_path = str((S / 'SOURCE_ALIASES.json').relative_to(R))
 external_path = str((S / 'EXTERNAL_BINDING.json').relative_to(R))
 auxiliary = {alias_path: encoded(aliases), external_path: encoded(external)}
 for (n, b) in (evidence or {}).items():
  if not (R / n).is_relative_to(S) or Path(n).name in {'SOURCE_FREEZE.json', 'SOURCE_QUALIFICATION.json', 'REMOTE_READY_RECEIPT.json'}:
   raise ValueError('GATE_EVIDENCE_SCOPE')
  auxiliary[n] = b
 identity = sha(encoded(dict(parent_sha256=sha(raw), files={n: h for (n, h) in own.items() if n.endswith('.py')})))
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

def native_error_interceptor_bound():
 import re
 import shutil
 import subprocess
 if os.sched_getaffinity(0) != {0}:
  raise ValueError('STATIC_ELF_CPU0_ONLY')
 p = Path('/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/site-packages/mujoco/_functions.cpython-310-x86_64-linux-gnu.so')
 before = p.stat()
 raw = p.read_bytes()
 if len(raw) > 16777216 or sha(raw) != '661fb431593e6158a12735c2a4ab10823995469eac160d877384dc601e1dd7b6':
  raise ValueError('FIXED_INSTALLED_FUNCTIONS_ELF_CHANGED')
 tool = Path(shutil.which('objdump')).resolve()
 q = subprocess.run([str(tool), '-d', '-w', str(p)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
 if q.returncode or len(q.stdout) > 67108864:
  raise ValueError('DISASM_FAIL')
 lines = q.stdout.decode().splitlines()
 copies = [i for (i, x) in enumerate(lines) if re.search('\\bcall\\b.*<strncpy@plt>', x)]
 steps = [i for (i, x) in enumerate(lines) if re.search('\\bcall\\b.*<mj_step@plt>', x)]
 if len(copies) != 1 or len(steps) != 1:
  raise ValueError('NONUNIQUE_COPY_OR_NATIVE_STEP_SITE')
 handler = '\n'.join(lines[copies[0] - 15:copies[0] + 8])
 step = '\n'.join(lines[steps[0] - 25:steps[0] + 12])

 def ordered(text, patterns):
  pos = 0
  for pattern in patterns:
   found = text.find(pattern, pos)
   if found < 0:
    raise ValueError('HANDLER_SEQUENCE')
   pos = found + len(pattern)
 ordered(handler, ['b91b0:', 'mov    %rdi,%rbx', '<__tls_get_addr@plt>', 'mov    %rax,%r14', 'mov    %rax,%r15', 'lea    0xe8(%rax),%rdi', 'mov    $0x3ff,%edx', 'mov    %rbx,%rsi', '<strncpy@plt>', 'movb   $0x0,0x4e7(%r15)', 'lea    0x20(%r14),%rdi', 'mov    $0x1,%esi', '<__longjmp_chk@plt>'])
 ordered(step, ['# b91b0 ', '<_mjPRIVATE__set_tls_error_fn@plt>', '<__tls_get_addr@plt>', 'lea    0x20(%rax),%rdi', '<_setjmp@plt>', 'jne    ba675 ', '<mj_step@plt>', '<_mjPRIVATE__set_tls_error_fn@plt>'])
 if 1255 - 232 != 1023:
  raise ValueError('TERMINATOR_OFFSET')
 after = p.stat()
 if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
  raise ValueError('ELF_CHANGED')
 return dict(scope='V2303_ACTUAL_INSTALLED_ERROR_INTERCEPTOR_MACHINE_CODE', static_native_C_message_copy_bound_verified=True, source_qualification=False, model_authority=False, binding_path=str(p), binding_sha256=sha(raw), binding_bytes=len(raw), objdump_path=str(tool), objdump_sha256=sha(tool.read_bytes()), disassembly_sha256=sha(q.stdout), disassembly_bytes=len(q.stdout), direct_strncpy_sites=1, direct_mj_step_sites=1, handler_RVA='0xb91b0', mj_step_call_RVA='0xba656', message_destination_TLS_offset=232, maximum_copied_message_bytes=1023, terminating_NUL_TLS_offset=1255, handler_disassembly=handler, step_wrapper_disassembly=step, includes_native_message_NUL=True, limitations=['C-message buffer only, before Python repr/JSON expansion', 'Does not bound arbitrary Python exceptions or their cause/context chains', 'Does not qualify callback/global/loader state or error_already_set path', 'Other model constructors and MuJoCo APIs not covered', 'No new Source/model/native/replay/scientific audit/formal result'], numerical_packages_loaded=any((n in sys.modules for n in ('numpy', 'mujoco', 'scipy'))), common120=[72, 7, 53, 12, 48], mechanism20=[8, 8, 2, 2], new8=0)
if __name__ == '__main__':
 print(encoded(native_error_interceptor_bound()).decode(), end='')
