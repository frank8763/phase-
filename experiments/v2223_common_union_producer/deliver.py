"""One independent reporting sync, stdin archive upload, no disk transport copy."""
import base64
import fcntl
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time

R=Path(__file__).resolve().parents[2]
S=R/'runs/v2152_weekend_research_program'
C=Path(__file__).resolve().parent
GH=R/'tools/phase_storage_20261107/vendor/gh'
REPO='frank8763/phase-'
TAG='phase-v2223-common-union-source-20261128'
J=S/'V2223_REMOTE_OPERATIONS.jsonl'
PROOF=S/'V2223_REMOTE_CLOSURE.json'
INDEX=S/'V2223_REMOTE_INDEX.json.gz'
START=time.monotonic()
sha=lambda b:hashlib.sha256(b).hexdigest()
TOOL=sha(GH.read_bytes())

def budget(extra=0):
    pre=json.loads((S/'COMMON_UNION_PRODUCER_PRECHARGE.json').read_bytes())
    used=sum(int(subprocess.check_output(['du','-sx','-B1',str(p)],timeout=10).split()[0]) for p in [S,R/'runs/v2181_combined_close_reservation'])
    assert used+extra<=pre['joint_before']+pre['maximum_added_allocated']<=2097152
    assert time.monotonic()-START<900

def put(path,value):
    raw=json.dumps(value,separators=(',',':'),allow_nan=False).encode()+b'\n'
    budget((len(raw)+4095)//4096*4096)
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())

def log(value):
    raw=json.dumps(dict(unix=time.time(),**value),separators=(',',':')).encode()+b'\n'
    assert (J.stat().st_size if J.exists() else 0)+len(raw)<=8192
    budget(4096)
    with J.open('ab') as f:f.write(raw);f.flush();os.fsync(f.fileno())

def call(args,*,input=None,timeout=60,mutation=None):
    budget()
    if mutation:log(dict(claim=mutation))
    try:q=subprocess.run(args,cwd=R,input=input,capture_output=True,timeout=timeout,env=dict(os.environ,GODEBUG='http2client=0'))
    except BaseException as e:
        if mutation:log(dict(unknown=mutation,error=repr(e)))
        raise
    assert len(q.stdout)<=16777216 and len(q.stderr)<=65536
    if mutation:log(dict(returned=mutation,rc=q.returncode,stdout_sha256=sha(q.stdout),stderr_sha256=sha(q.stderr)))
    assert q.returncode==0,'IO_RC:'+str(q.returncode)+':'+q.stderr.decode(errors='replace')[-200:]
    return q.stdout

def gh(args,**kw):
    assert sha(GH.read_bytes())==TOOL
    return call([str(GH),*args],**kw)

def check(raw,rows):
    wanted={r['path']:r for r in rows};seen=set()
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
        for m in t:
            assert m.isfile() and m.name in wanted and m.name not in seen
            b=t.extractfile(m).read();r=wanted[m.name]
            assert len(b)==m.size==r['bytes'] and sha(b)==r['sha256'];seen.add(m.name)
    assert seen==set(wanted)

def execute():
    assert os.sched_getaffinity(0)=={5} and not any(p.exists()for p in [J,PROOF,INDEX])
    review=sha((R/'REVIEW_PENDING').read_bytes())
    assert review=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    assert not call(['git','diff','--cached','--name-only']).strip()
    parent=call(['git','rev-parse','HEAD']).decode().strip()
    assert parent=='5845e89c6a5e9e443a14c8466868ed51ad05829b'
    names=[str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]
    names += ['CURRENT_EXPERIMENT.json','RESEARCH_STATUS.md',str((S/'LATEST_HANDOFF.md').relative_to(R))]
    names += [str((S/n).relative_to(R))for n in ['COMMON_UNION_PRODUCER_PRECHARGE.json','COMMON_UNION_PRODUCER_SOURCE_AND_SAVED.json','CHECKPOINT_V2223_SHARED_PRODUCER.json']]
    names=sorted(set(names));store={};rows=[]
    for n in names:
        p=R/n;assert p.is_file()and not p.is_symlink()and p.resolve().is_relative_to(R)
        raw=p.read_bytes();raw.decode();assert len(raw)<=2097152
        store[n]=raw;rows.append(dict(path=n,bytes=len(raw),sha256=sha(raw)))
    assert sum(map(len,store.values()))<=8388608
    call(['git','add','-f','--',*names],mutation='stage_V2223')
    call(['git','-c','gc.auto=0','commit','-m','Separate shared union observation producer from SCCR residual policy'],mutation='commit_V2223')
    head=call(['git','rev-parse','HEAD']).decode().strip()
    call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='unique_push_V2223')
    assert call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    for r in rows:
        oid=call(['git','rev-parse',head+':'+r['path']]).decode().strip()
        b=json.loads(gh(['api','repos/'+REPO+'/git/blobs/'+oid]))
        assert b['encoding']=='base64'and b['sha']==oid
        data=base64.b64decode(b['content']);assert len(data)==b['size']==r['bytes']and sha(data)==r['sha256']
        r['actual_remote_git_blob_oid']=oid
    buf=io.BytesIO()
    with gzip.GzipFile(fileobj=buf,mode='wb',mtime=0) as gz:
        with tarfile.open(fileobj=gz,mode='w|') as t:
            for r in rows:
                m=tarfile.TarInfo(r['path']);m.size=r['bytes'];m.mode=0o644;m.mtime=0;t.addfile(m,io.BytesIO(store[r['path']]))
    archive=buf.getvalue();check(archive,rows)
    index=dict(scope='V2223_SOURCE_SAVED_DATA_REPORTING_NOT_RUNTIME_SOURCE_QUALIFICATION',commit=head,parent=parent,files=rows,archive=dict(name='COMMON_UNION_SOURCE.tar.gz',bytes=len(archive),sha256=sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=sha(archive))],original_models_Source_physics_replay_audit=0)
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    packed=gzip.compress(rawindex,mtime=0);assert len(packed)<=8192;budget(8192)
    with INDEX.open('xb') as f:f.write(packed);f.flush();os.fsync(f.fileno())
    lookup=subprocess.run([str(GH),'api','repos/'+REPO+'/releases/tags/'+TAG],cwd=R,capture_output=True,timeout=30)
    assert lookup.returncode!=0 and b'404'in lookup.stderr,'TAG_NOT_DEFINITELY_ABSENT'
    release=json.loads(gh(['api','--method','POST','repos/'+REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2223 common union producer source integration','-f','body=New source and one real saved initial packet join. No sampler constructor, live sensor or actor execution. Camera remains restricted to ticks0/5/10; raw virtual history authenticity and complete original capture are unqualified. Formal48 remain unexecuted.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create_V2223_release',timeout=30))
    uploaded=[]
    for name,content,ctype in [('COMMON_UNION_SOURCE.tar.gz',archive,'application/gzip'),('COMMON_UNION_SOURCE.INDEX.json',rawindex,'application/json')]:
        url=release['upload_url'].split('{')[0]+'?name='+name
        asset=json.loads(gh(['api','--method','POST',url,'-H','Content-Type: '+ctype,'--input','-'],input=content,mutation='upload_'+name,timeout=60))
        assert asset['name']==name and asset['size']==len(content)
        remote=gh(['api','-H','Accept: application/octet-stream','repos/'+REPO+'/releases/assets/'+str(asset['id'])])
        assert len(remote)==len(content)and sha(remote)==sha(content)
        if name.endswith('.tar.gz'):check(remote,rows)
        uploaded.append(dict(name=name,asset_id=asset['id'],bytes=len(remote),sha256=sha(remote)))
    assert all(sha((R/r['path']).read_bytes())==r['sha256']for r in rows)
    assert sha((R/'REVIEW_PENDING').read_bytes())==review
    put(PROOF,dict(passed=True,commit=head,parent=parent,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(rows),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=sha(archive),index_sha256=sha(rawindex),compressed_index_sha256=sha(packed),assets=uploaded,upload_transport='stdin_in_memory_no_disk_archive_or_index_copy',temporary_disk_transport_copies_created=0,eligible_local_transport_duplicates_to_delete=0,allocated_transport_bytes_removed=0,new_global_capacity_credit=0,no_original_inputs_sources_or_anchors_deleted=True,all_source_inputs_retained=True,old_V2222_untouched=True,models_Source_physics_replay_audit=0,REVIEW_exact=True,both_locks_held=True,late_closure_not_archive_member=True,created_unix=time.time()))
    print(json.dumps(dict(passed=True,commit=head,release_url=release['html_url'],members=len(rows),temporary_disk_transport_copies_created=0)))

if __name__=='__main__':
    handles=[]
    try:
        for name in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/name).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);handles.append(f)
        execute()
    except BaseException as e:
        if not PROOF.exists():put(PROOF,dict(passed=False,first_error=repr(e),no_blind_retry=True,unknown_mutations_require_read_only_reconciliation=True))
        print(json.dumps(dict(passed=False,first_error=repr(e))));raise SystemExit(1)
    finally:
        for f in handles:f.close()
