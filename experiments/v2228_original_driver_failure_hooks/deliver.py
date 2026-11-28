"""New independent reporting round; use previously exercised sized-RAM IO."""
import base64,fcntl,gzip,hashlib,importlib.util,io,json,os,subprocess,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2]
S=R/'runs/v2152_weekend_research_program'
C=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('v2228_reused_pure_IO',R/'experiments/v2223_common_union_producer/deliver.py')
d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
d.J=S/'V2228_REMOTE_OPERATIONS.jsonl';d.PROOF=S/'V2228_STORAGE_BARRIER.json';d.INDEX=S/'V2228_REMOTE_INDEX.json.gz'
TAG='phase-v2228-original-driver-failure-hooks-20261129'

def budget(extra=0):
    pre=json.loads((S/'ORIGINAL_FAILURE_DRIVER_HOOK_PRECHARGE.json').read_bytes())
    used=sum(int(subprocess.check_output(['du','-sx','-B1',str(p)],timeout=10).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
    assert used+extra<=pre['joint_before']+pre['maximum_added_allocated']<=2097152
    assert time.monotonic()-d.START<900
d.budget=budget

def readonly_json(args):
    try:return json.loads(d.gh(args))
    except AssertionError as e:
        assert 'EOF'in str(e),'NOT_TRANSIENT_READ_EOF'
        d.log(dict(read_only_EOF_once=True,request_sha256=d.sha(json.dumps(args).encode())))
        return json.loads(d.gh(args))

def upload(release,name,raw,ctype):
    fd=os.memfd_create('phase_V2228_transport',0)
    try:
        with os.fdopen(os.dup(fd),'wb')as f:f.write(raw);f.flush()
        os.lseek(fd,0,os.SEEK_SET);assert os.fstat(fd).st_size==len(raw)
        budget();assert d.sha(d.GH.read_bytes())==d.TOOL
        d.log(dict(claim='upload_'+name,bytes=len(raw)))
        url=release['upload_url'].split('{')[0]+'?name='+name
        q=subprocess.run([str(d.GH),'api','--method','POST',url,'-H','Content-Type: '+ctype,'-H','Content-Length: '+str(len(raw)),'--input','/proc/self/fd/'+str(fd)],cwd=R,capture_output=True,timeout=60,pass_fds=(fd,),env=dict(os.environ,GODEBUG='http2client=0'))
        d.log(dict(returned='upload_'+name,rc=q.returncode,stdout_sha256=d.sha(q.stdout),stderr_sha256=d.sha(q.stderr)))
        if q.returncode==0:a=json.loads(q.stdout)
        else:
            # Reconcile actual server state; never blindly upload twice.
            assets=readonly_json(['api','repos/'+d.REPO+'/releases/'+str(release['id'])+'/assets?per_page=100'])
            matching=[x for x in assets if x['name']==name];assert len(matching)==1,'UPLOAD_UNRESOLVED_NO_RETRY'
            a=matching[0]
        assert a['name']==name and a['size']==len(raw)
        remote=d.gh(['api','-H','Accept: application/octet-stream','repos/'+d.REPO+'/releases/assets/'+str(a['id'])])
        assert len(remote)==len(raw)and d.sha(remote)==d.sha(raw)
        return a,remote
    finally:os.close(fd)

def execute():
    assert os.sched_getaffinity(0)=={5}and not any(p.exists()for p in [d.J,d.PROOF,d.INDEX])
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    assert not d.call(['git','diff','--cached','--name-only']).strip()
    parent=d.call(['git','rev-parse','HEAD']).decode().strip();assert parent=='42f8c8976faf02e4b9ea981896d7000c8c58fc99'
    names=[str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]
    names += [str((S/n).relative_to(R))for n in ['ORIGINAL_FAILURE_DRIVER_HOOK_PRECHARGE.json','ORIGINAL_FAILURE_DRIVER_HOOK_SOURCE.json','ORIGINAL_FAILURE_DRIVER_HOOK_SOURCE_FIXED.json']]
    store={};rows=[]
    for n in sorted(names):
        p=R/n;assert p.is_file()and not p.is_symlink();raw=p.read_bytes();raw.decode();assert len(raw)<=2097152
        store[n]=raw;rows.append(dict(path=n,bytes=len(raw),sha256=d.sha(raw)))
    d.call(['git','add','-f','--',*sorted(names)],mutation='stage_V2228')
    d.call(['git','-c','gc.auto=0','commit','-m','Integrate dormant original-driver failed-state retention hooks'],mutation='commit_V2228')
    head=d.call(['git','rev-parse','HEAD']).decode().strip()
    d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='unique_push_V2228')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    for r in rows:
        oid=d.call(['git','rev-parse',head+':'+r['path']]).decode().strip()
        blob=readonly_json(['api','repos/'+d.REPO+'/git/blobs/'+oid]);assert blob['encoding']=='base64'and blob['sha']==oid
        raw=base64.b64decode(blob['content']);assert len(raw)==blob['size']==r['bytes']and d.sha(raw)==r['sha256'];r['actual_remote_git_blob_oid']=oid
    buf=io.BytesIO()
    with gzip.GzipFile(fileobj=buf,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as t:
            for r in rows:
                m=tarfile.TarInfo(r['path']);m.size=r['bytes'];m.mode=0o644;m.mtime=0;t.addfile(m,io.BytesIO(store[r['path']]))
    archive=buf.getvalue();d.check(archive,rows)
    index=dict(scope='V2228_DORMANT_DRIVER_SOURCE_INTEGRATION_NOT_RUNTIME_OR_SCIENTIFIC_QUALIFICATION',commit=head,parent=parent,files=rows,archive=dict(name='DRIVER_FAILURE_HOOKS.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    packed=gzip.compress(rawindex,mtime=0);assert len(packed)<=4096;budget(4096)
    with d.INDEX.open('xb')as f:f.write(packed);f.flush();os.fsync(f.fileno())
    lookup=subprocess.run([str(d.GH),'api','repos/'+d.REPO+'/releases/tags/'+TAG],cwd=R,capture_output=True,timeout=30)
    assert lookup.returncode!=0 and b'404'in lookup.stderr,'TAG_NOT_DEFINITELY_ABSENT'
    creation=['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2228 dormant driver failure hooks','-f','body=Source integration only. Explicit first-statement runtime denial. Declared-hook erasure recovers exact original PSF driver AST; original controller, goal, full stop, error stop and replay gates retained. Initial indentation failure and its source bytes preserved, corrected before any freeze. No driver import or execution, Source qualification, model, physics, replay or audit. Failure-writer escrow and complete capture remain unqualified. Formal48 unexecuted. Late closure metadata remains LOCAL.','-F','draft=false','-F','prerelease=false','-f','make_latest=false']
    try:release=json.loads(d.gh(creation,mutation='create_V2228_release',timeout=30))
    except AssertionError as e:
        assert 'EOF'in str(e)
        q=subprocess.run([str(d.GH),'api','repos/'+d.REPO+'/releases/tags/'+TAG],cwd=R,capture_output=True,timeout=30)
        if q.returncode==0:release=json.loads(q.stdout);assert release['target_commitish']==head
        else:
            assert b'404'in q.stderr,'UNKNOWN_CREATE_NO_RETRY'
            d.log(dict(create_EOF_reconciled_tag_actual404=True))
            release=json.loads(d.gh(creation,mutation='create_after_definite404_V2228',timeout=30))
    assets=[]
    for name,raw,ctype in [('DRIVER_FAILURE_HOOKS.tar.gz',archive,'application/gzip'),('DRIVER_FAILURE_HOOKS.INDEX.json',rawindex,'application/json')]:
        a,remote=upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/r['path']).read_bytes())==r['sha256']for r in rows)
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    d.put(d.PROOF,dict(passed=True,commit=head,parent=parent,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(rows),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),compressed_index_sha256=d.sha(packed),assets=assets,sized_RAM_transport_no_disk_archive=True,temporary_disk_transport_copies=0,eligible_local_transport_duplicates=0,new_global_credit=0,original_inputs_sources_anchors_retained=True,original_Source_model_NN_renderer_physics_replay_audit=0,REVIEW_exact=True,both_locks_held=True,late_closure_LOCAL_not_in_archive=True,created_unix=time.time()))
    print(json.dumps(dict(passed=True,commit=head,release_url=release['html_url'],members=len(rows))))

if __name__=='__main__':
    handles=[]
    try:
        for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);handles.append(f)
        execute()
    except BaseException as e:
        if not d.PROOF.exists():d.put(d.PROOF,dict(passed=False,first_error=repr(e),no_blind_retry=True))
        print(json.dumps(dict(passed=False,first_error=repr(e))));raise SystemExit(1)
    finally:
        for f in handles:f.close()
