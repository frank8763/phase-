"""Back up one generated cache, then exact eligible duplicate cleanup."""
import base64,fcntl,gzip,importlib.util,io,json,os,subprocess,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('v2225_pure_IO',R/'experiments/v2223_common_union_producer/deliver.py')
d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
d.J=S/'V2225_REMOTE_OPERATIONS.jsonl';d.INDEX=S/'V2225_REMOTE_INDEX.json.gz';d.PROOF=S/'V2225_STORAGE_BARRIER_CHECKPOINT.json'
TAG='phase-v2225-closed-font-cache-cleanup-20261128'

def budget(extra=0):
    pre=json.loads((S/'FONT_CACHE_CLEANUP_PRECHARGE.json').read_bytes())
    used=sum(int(subprocess.check_output(['du','-sx','-B1',str(p)],timeout=10).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
    assert used+extra<=pre['joint_before']+pre['maximum_added_before_cleanup']<=2097152
    assert time.monotonic()-d.START<900
d.budget=budget

def log(value):
    raw=json.dumps(dict(unix=time.time(),**value),separators=(',',':')).encode()+b'\n'
    old=d.J.stat().st_size if d.J.exists()else 0;assert old+len(raw)<=4096
    budget(((old+len(raw)+4095)//4096-(old+4095)//4096)*4096)
    with d.J.open('ab')as f:f.write(raw);f.flush();os.fsync(f.fileno())
d.log=log

def read_json(args):
    try:return json.loads(d.gh(args))
    except AssertionError as e:
        assert 'EOF'in str(e)
        log(dict(read_only_EOF_once=True));return json.loads(d.gh(args))

def identity(p):
    assert p.is_file()and not p.is_symlink()
    st=p.stat()
    return dict(path=str(p.relative_to(R)),bytes=st.st_size,allocated=st.st_blocks*512,sha256=d.sha(p.read_bytes()),mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino,nlink=st.st_nlink)

def upload(release,name,raw,ctype):
    fd=os.memfd_create('phase_V2225_transport',0)
    try:
        with os.fdopen(os.dup(fd),'wb')as f:f.write(raw);f.flush()
        os.lseek(fd,0,os.SEEK_SET);assert os.fstat(fd).st_size==len(raw)
        budget();assert d.sha(d.GH.read_bytes())==d.TOOL
        log(dict(claim='upload_'+name,bytes=len(raw)))
        url=release['upload_url'].split('{')[0]+'?name='+name
        q=subprocess.run([str(d.GH),'api','--method','POST',url,'-H','Content-Type: '+ctype,'-H','Content-Length: '+str(len(raw)),'--input','/proc/self/fd/'+str(fd)],cwd=R,capture_output=True,timeout=60,pass_fds=(fd,),env=dict(os.environ,GODEBUG='http2client=0'))
        log(dict(returned='upload_'+name,rc=q.returncode,stdout_sha256=d.sha(q.stdout),stderr_sha256=d.sha(q.stderr)))
        if q.returncode==0:a=json.loads(q.stdout)
        else:
            assets=read_json(['api','repos/'+d.REPO+'/releases/'+str(release['id'])+'/assets?per_page=100'])
            match=[a for a in assets if a['name']==name];assert len(match)==1,'UPLOAD_UNRESOLVED_NO_RETRY';a=match[0]
        assert a['name']==name and a['size']==len(raw)
        remote=d.gh(['api','-H','Accept: application/octet-stream','repos/'+d.REPO+'/releases/assets/'+str(a['id'])])
        assert len(remote)==len(raw)and d.sha(remote)==d.sha(raw)
        return a,remote
    finally:os.close(fd)

def execute():
    assert os.sched_getaffinity(0)=={5}and not any(p.exists()for p in [d.J,d.INDEX,d.PROOF])
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    pre=json.loads((S/'FONT_CACHE_CLEANUP_PRECHARGE.json').read_bytes());candidate=R/pre['candidate']['path']
    assert identity(candidate)==pre['candidate'] and pre['not_scientific_raw_currentinput_source_or_anchor']
    assert not d.call(['git','diff','--cached','--name-only']).strip()
    parent=d.call(['git','rev-parse','HEAD']).decode().strip();assert parent=='3e0c727a1261d3c7e98c74fa31118e4ff962913f'
    names=sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]+[str((S/'FONT_CACHE_CLEANUP_PRECHARGE.json').relative_to(R))])
    store={};rows=[]
    for n in names:
        p=R/n;assert p.is_file()and not p.is_symlink();b=p.read_bytes();b.decode();store[n]=b;rows.append(dict(path=n,bytes=len(b),sha256=d.sha(b)))
    d.call(['git','add','-f','--',*names],mutation='stage_V2225')
    d.call(['git','-c','gc.auto=0','commit','-m','Back up closed renderer font cache before exact duplicate cleanup'],mutation='commit_V2225')
    head=d.call(['git','rev-parse','HEAD']).decode().strip()
    d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='unique_push_V2225')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    for r in rows:
        oid=d.call(['git','rev-parse',head+':'+r['path']]).decode().strip();blob=read_json(['api','repos/'+d.REPO+'/git/blobs/'+oid])
        raw=base64.b64decode(blob['content']);assert blob['encoding']=='base64'and blob['sha']==oid and len(raw)==blob['size']==r['bytes']and d.sha(raw)==r['sha256'];r['actual_remote_git_blob_oid']=oid
    raw=candidate.read_bytes();n=str(candidate.relative_to(R));store[n]=raw;rows.append(dict(path=n,bytes=len(raw),sha256=d.sha(raw),generated_cache_Release_only=True))
    buf=io.BytesIO()
    with gzip.GzipFile(fileobj=buf,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as t:
            for r in rows:
                m=tarfile.TarInfo(r['path']);m.size=r['bytes'];m.mtime=0;m.mode=0o644;t.addfile(m,io.BytesIO(store[r['path']]))
    archive=buf.getvalue();d.check(archive,rows)
    index=dict(scope='GENERATED_CLOSED_RENDER_CACHE_NOT_SCIENTIFIC_RAW_INPUT_OR_SOURCE',commit=head,parent=parent,files=rows,archive=dict(name='CLOSED_FONT_CACHE.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))],exact_cleanup_candidate=pre['candidate'])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    packed=gzip.compress(rawindex,mtime=0);assert len(packed)<=4096;budget(4096)
    with d.INDEX.open('xb')as f:f.write(packed);f.flush();os.fsync(f.fileno())
    lookup=subprocess.run([str(d.GH),'api','repos/'+d.REPO+'/releases/tags/'+TAG],cwd=R,capture_output=True,timeout=30)
    assert lookup.returncode!=0 and b'404'in lookup.stderr,'TAG_NOT_DEFINITELY_ABSENT'
    args=['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2225 closed generated font-cache cleanup','-f','body=Exact backup of ONE generated font-discovery cache from closed V2197 renderer, with cleanup manifest. Not scientific raw data or a source/current-input anchor. No render retry, Source, model, physical experiment, replay or audit. Formal48 remain unexecuted. Late closure metadata remains LOCAL.','-F','draft=false','-F','prerelease=false','-f','make_latest=false']
    try:release=json.loads(d.gh(args,mutation='create_V2225_release',timeout=30))
    except AssertionError as e:
        assert 'EOF'in str(e)
        q=subprocess.run([str(d.GH),'api','repos/'+d.REPO+'/releases/tags/'+TAG],cwd=R,capture_output=True,timeout=30)
        if q.returncode==0:release=json.loads(q.stdout);assert release['target_commitish']==head
        else:
            assert b'404'in q.stderr,'UNKNOWN_CREATE_NO_RETRY';log(dict(create_EOF_reconciled_actual404=True))
            release=json.loads(d.gh(args,mutation='create_after_actual404_V2225',timeout=30))
    assets=[]
    for name,raw,ctype in [('CLOSED_FONT_CACHE.tar.gz',archive,'application/gzip'),('CLOSED_FONT_CACHE.INDEX.json',rawindex,'application/json')]:
        a,remote=upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/r['path']).read_bytes())==r['sha256']for r in rows)
    assert identity(candidate)==pre['candidate']
    log(dict(exact_remote_verified_cleanup_candidate=pre['candidate'],release_id=release['id']))
    candidate.unlink() # exact eligible generated-cache duplicate; keep empty dir
    assert not candidate.exists()
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    d.put(d.PROOF,dict(passed=True,scope=index['scope'],commit=head,parent=parent,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=3,release_members=4,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),compressed_index_sha256=d.sha(packed),actual_remote_block_member_whole_index_SHA=True,assets=assets,exact_cleanup_identity=pre['candidate'],generated_cache_allocated_bytes_removed=pre['candidate']['allocated'],empty_directory_retained=True,new_global_credit=0,baseline_unchanged=14873092096,global_cap_unchanged=16106127360,joint_cap_unchanged=2097152,no_scientific_raw_currentinput_source_anchor_deleted=True,no_render_retry=True,original_Source_NN_model_physics_replay_audit=0,common120=dict(closed=72,whole=7,valid=53,technical=12,unexecuted=48),mechanism20_whole=8,new8_executed=0,mechanism_gain=False,original_jobs_running=False,REVIEW_exact=True,both_locks_held=True,checkpoint_barrier_after_archive_LOCAL=True,next='Metadata room only recovered. Full capture/contact/source/camera-driver/independent-audit gates remain unqualified; no original admission from this cleanup.',created_unix=time.time()))
    print(json.dumps(dict(passed=True,release_url=release['html_url'],allocated_cache_removed=pre['candidate']['allocated'],new_global_credit=0)))

if __name__=='__main__':
    handles=[]
    try:
        for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);handles.append(f)
        execute()
    except BaseException as e:
        try:log(dict(first_error=repr(e),no_blind_retry=True,cache_retained_unless_exact_cleanup_already_logged=True))
        except BaseException:pass
        print(json.dumps(dict(passed=False,first_error=repr(e))));raise SystemExit(1)
    finally:
        for f in handles:f.close()
