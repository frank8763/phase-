"""Prospective full-Python manifest/member-index sizing, no freeze is written."""
import hashlib
import json
import os
import time
from pathlib import Path
from budget import R,S,SOURCE

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def raw(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()+b'\n'

def candidate_plan():
    begin=time.monotonic();seen=set()
    def inherited(path):
        path=path.resolve();assert path.is_relative_to(R/'runs')and path.name=='SOURCE_FREEZE.json'
        assert path not in seen and len(seen)<64 and path.stat().st_size<=4194304
        seen.add(path);record=json.loads(path.read_bytes());files={}
        if'inherit_freeze_path'in record:
            p=R/record['inherit_freeze_path'];assert sha(p)==record['inherit_freeze_sha256'];files.update(inherited(p))
        assert all(n not in files or files[n]==h for n,h in record['files'].items());files.update(record['files']);return files
    parent=R/'runs/v2185_raw_command_original_response/SOURCE_FREEZE.json';old=inherited(parent);assert len(old)==29707
    new={};sizes={};count=0
    for domain in ['experiments','current','runtime','tools']:
        for path in sorted((R/domain).rglob('*.py')):
            if path.is_symlink():continue
            assert path.is_file()and path.resolve().is_relative_to(R)
            name=str(path.relative_to(R));h=sha(path);count+=1
            if name in old:assert old[name]==h,'FROZEN_PYTHON_CHANGED:'+name
            else:new[name]=h;sizes[name]=path.stat().st_size
    manifest=dict(schema=1,scope='PROSPECTIVE_FULL_PYTHON_DOMAIN_PREPARATION_NOT_SOURCE_FREEZE',
        inherit_freeze_path=str(parent.relative_to(R)),inherit_freeze_sha256=sha(parent),
        domain=['experiments','current','runtime','tools'],files=new)
    manifest_bytes=raw(manifest)
    # Manifest is itself a source archive member. The other source paths and
    # expected content hashes are known before qualification/remote packaging.
    records=[[name,new[name],sizes[name]]for name in sorted(new)]
    index=dict(schema=1,scope='PROSPECTIVE_SOURCE_MEMBER_INDEX_NOT_REMOTE_PROOF',files=records,
        archive_sha256='0'*64,archive_bytes=None,archive_blocks=[],
        manifest_member=['SOURCE_FREEZE.json',hashlib.sha256(manifest_bytes).hexdigest(),len(manifest_bytes)])
    index_bytes=raw(index)
    # Conservative worst-case per-file remote Git proof even if only the new
    # scope's code needs Git transport. This map is not actual remote evidence.
    git_bytes=raw(dict(scope='SIZE_PLACEHOLDER_NOT_REMOTE_GIT_PROOF',actual_remote_Git_members_SHA256=new,
        sole_commit='0'*40,push_attempted=False,ref_verified=False))
    reserve=64*1024
    allocated=sum(((len(x)+4095)//4096)*4096 for x in [manifest_bytes,index_bytes,git_bytes])+reserve
    return dict(full_python_count=count,inherited_count=29707,new_count=len(new),union_count=29707+len(new),
        manifest_bytes=len(manifest_bytes),member_index_bytes=len(index_bytes),worst_remote_Git_map_bytes=len(git_bytes),
        other_source_control_bytes_reserved=reserve,preparation_allocated_upper=allocated,preparation_cap=SOURCE,
        preparation_fits=allocated<=SOURCE,manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
        member_index_sha256=hashlib.sha256(index_bytes).hexdigest(),git_size_placeholder_sha256=hashlib.sha256(git_bytes).hexdigest(),
        source_manifest_or_index_or_Git_proof_file_written=False,Source_qualification_or_remote_claim=False,
        actual_native_data_import_alias_closure_qualified=False,all_inherited_source_bytes_reverified=False,
        original_modules_models_Physics_replay_audit_executed=0,wall_s=time.monotonic()-begin)

if __name__=='__main__':
    import datetime
    assert os.sched_getaffinity(0)=={5}and not S.exists()
    result=candidate_plan();assert result['wall_s']<120
    result.update(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        scope='ACTUAL_SERIALIZED_CANDIDATE_SOURCE_AND_MEMBER_INDICES_SIZE_ONLY',source_sha256=sha(Path(__file__)))
    data=raw(result);assert len(data)<=8192
    p=R/'runs/v2152_weekend_research_program/FULL_DOMAIN_SOURCE_INDICES_PREFLIGHT.json';assert not p.exists()
    with p.open('xb')as f:f.write(data)
    print(json.dumps(result))
