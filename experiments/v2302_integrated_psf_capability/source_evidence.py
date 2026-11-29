"""Build an immutable core and an independent late recovery receipt.

This module grants no Source or model authority. Gates stay false while evidence
is missing. The late receipt is bound to core bytes and must be read remotely.
"""
import hashlib
import json
import os
from pathlib import Path
import sys

R=Path(__file__).resolve().parents[2]
D=Path(__file__).resolve().parent
S=R/'runs/v2302_integrated_psf_capability'
K='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'

def sha(raw):return hashlib.sha256(raw).hexdigest()

def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def inherited():
    from experiments.v2302_integrated_psf_capability.capacity import inherit
    path=R/'runs/v2151_psf_wrapper_identity_binding/SOURCE_FREEZE.json'
    raw=path.read_bytes()
    if sha(raw)!='aa445b8aa20dd95358437c512970a0f079ff031711146cf369571b9c3a40c90a':
        raise ValueError('INHERITED_SOURCE_MANIFEST_CHANGED')
    return path,raw,inherit(path,json.loads(raw))['files']

def alias_map(files):
    rows={}
    for name in files:
        p=R/name
        for q in (p,*p.parents):
            if q==R.parent:break
            if q.is_symlink():
                target=q.resolve()
                if not target.is_relative_to(R)or not target.is_file():
                    raise ValueError('ONLY_PHASE_REGULAR_FILE_ALIASES')
                key=str(q.relative_to(R))
                row=dict(link=os.readlink(q),target=str(target.relative_to(R)),
                         sha256=sha(target.read_bytes()))
                if key in rows and rows[key]!=row:raise ValueError('ALIAS_RACE')
                rows[key]=row
    return rows

def core(external,evidence=None):
    """Returns bytes in RAM. Caller must charge, freeze and recover them once."""
    parent,raw,old=inherited()
    aliases=alias_map(old)
    own={str(p.relative_to(R)):sha(p.read_bytes())
         for p in sorted(D.iterdir()) if p.is_file()and not p.is_symlink()}
    alias_path=str((S/'SOURCE_ALIASES.json').relative_to(R))
    external_path=str((S/'EXTERNAL_BINDING.json').relative_to(R))
    auxiliary={alias_path:encoded(aliases),external_path:encoded(external)}
    for n,b in (evidence or {}).items():
        if not (R/n).is_relative_to(S) or Path(n).name in {'SOURCE_FREEZE.json','SOURCE_QUALIFICATION.json','REMOTE_READY_RECEIPT.json'}:
            raise ValueError('GATE_EVIDENCE_SCOPE')
        auxiliary[n]=b
    # Scientific identity excludes derived gate records, eliminating their own
    # source-hash cycle. All evidence is still bound by the complete core SHA.
    identity=sha(encoded(dict(parent_sha256=sha(raw),
        files={n:h for n,h in own.items()if n.endswith('.py')})))
    own.update({n:sha(b)for n,b in auxiliary.items()})
    # Runtime authority/receipts do not exist yet and are not guessed here.
    # Hashing a qualification containing its own hash cannot establish recovery.
    if any(Path(n).name in {'SOURCE_QUALIFICATION.json','REMOTE_READY_RECEIPT.json'}
           for n in own):raise ValueError('SELF_REFERENTIAL_CORE')
    freeze=dict(scope='V2302_IMMUTABLE_CORE_NOT_ADMISSION',
                inherit_freeze_path=str(parent.relative_to(R)),
                inherit_freeze_sha256=sha(raw),files=own,
                scientific_source_sha256=identity)
    return dict(freeze=encoded(freeze),auxiliary=auxiliary,
                merged_files=dict(old,**own),aliases=aliases)

def late_qualification(core_raw,scientific_sha,gates,recovery):
    """Only real, already obtained evidence may populate the late packet."""
    expected={'complete_capture_lifecycle','worst_case_capacity','model_initializer',
              'full_runtime_source_closure','original_replay','independent_auditor'}
    if set(gates)!=expected:raise ValueError('SIX_PRE_RECOVERY_GATES_REQUIRED')
    for kind,row in gates.items():
        if (row.get('passed')is not True or row.get('gate_kind')!=kind
            or row.get('synthetic_only')is not False
            or row.get('actual_source_sha256')!=scientific_sha
            or not row.get('evidence_path')or not row.get('evidence_sha256')):
            raise ValueError('REAL_GATE_UNQUALIFIED:'+kind)
    if (recovery.get('core_sha256')!=sha(core_raw)
        or recovery.get('all_actual_remote_block_member_whole_index_SHA')is not True
        or not recovery.get('actual_remote_git_blob_bytes')
        or not recovery.get('commit')or not recovery.get('release_id')):
        raise ValueError('ACTUAL_CORE_RECOVERY_REQUIRED')
    return encoded(dict(scope='V2302_COMPLETE_ORIGINAL_CAPABILITY_PREREQUISITES',
        passed=True,scientific_source_sha256=scientific_sha,
        core_sha256=sha(core_raw),gates=gates,remote_source_recovery=recovery))

def verify_late(qualification_raw,receipt_raw,core_raw,scientific_sha):
    q=json.loads(qualification_raw);r=json.loads(receipt_raw)
    if (q.get('scope')!='V2302_COMPLETE_ORIGINAL_CAPABILITY_PREREQUISITES'
        or q.get('passed')is not True
        or q.get('scientific_source_sha256')!=scientific_sha
        or q.get('core_sha256')!=sha(core_raw)):
        raise ValueError('LATE_QUALIFICATION_CORE_MISMATCH')
    if (r.get('qualification_sha256')!=sha(qualification_raw)
        or r.get('actual_remote_asset_bytes_sha256')!=sha(qualification_raw)
        or r.get('actual_remote_asset_size')!=len(qualification_raw)
        or r.get('core_sha256')!=sha(core_raw)
        or r.get('release_id')!=q['remote_source_recovery']['release_id']
        or not r.get('asset_id')or not r.get('actual_read_unix')):
        raise ValueError('LATE_PACKET_NOT_ACTUALLY_READ_BACK')
    # Revalidate all prerequisites even if a caller passes a bare PASS flag.
    expected=late_qualification(core_raw,scientific_sha,q['gates'],
                                q['remote_source_recovery'])
    if qualification_raw!=expected:raise ValueError('LATE_QUALIFICATION_BYTES')
    return q

def review():
    """Concrete current gaps, not a synthetic or scientific PASS."""
    if os.sched_getaffinity(0)not in ({0},{1},{3},{5}):
        raise ValueError('SOFTWARE_OR_IO_LANE')
    parent,raw,files=inherited();aliases=alias_map(files)
    checked={str(p.relative_to(R)):sha(p.read_bytes())
             for p in sorted(D.glob('*.py'))}
    for n in checked:compile((R/n).read_bytes(),str(R/n),'exec',dont_inherit=True)
    initial=R/'runs/v2137_psf_progress_control/components/PSF/actual'
    # Only immutable input identities: no old state replay or outcome re-audit.
    inputs={str(p.relative_to(R)):sha(p.read_bytes())for p in
            [initial/'INITIAL_FULL_STATE.npz',initial/'physics/INITIAL_STATE.npz',
             initial/'physics/scene_model.mjb',initial/'physics/SETUP.json']}
    first=(D/'PACKAGE_ABI_PREREQUISITE.json.gz').read_bytes()
    result=dict(scope='V2302_ACTUAL_SOURCE_INTEGRATION_REVIEW',passed=False,
        source_qualification=False,model_authority=False,
        inherited_members=len(files),actual_regular_file_aliases=len(aliases),
        alias_map_sha256=sha(encoded(aliases)),new_source_SHA256=checked,
        canonical_input_SHA256=inputs,first_package_probe_report_sha256=sha(first),
        explicit_bootstrap_failure_preserved=True,
        corrected_ABI_integer=3009000,
        circular_frozen_qualification_removed_in_new_late_packet_design=True,
        unresolved=['complete reachable Python exception text/chain bound',
                    'actual post-correction complete package/runtime binding',
                    'six genuine Source prerequisite records',
                    'actual core and late packet remote recovery',
                    'actual owner/peer execution and original replay/audit'],
        normal=0,error_stop=0,replay=0,scientific_audit=0,formal_executed=0,
        common120=[72,7,53,12,48],mechanism20=[8,8,2,2],new8=0)
    if sha((R/'REVIEW_PENDING').read_bytes())!=K:raise ValueError('REVIEW_CHANGED')
    return result

if __name__=='__main__':
    print(encoded(review()).decode(),end='')

