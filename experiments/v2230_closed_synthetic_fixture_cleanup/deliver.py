"""New exact synthetic-cache cleanup, HTTP1 readback, bounded RAM transport."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,tarfile,time,urllib.request
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('V2230_reused_RAM_transport',R/'experiments/v2224_typed_virtual_history/deliver.py')
x=importlib.util.module_from_spec(spec);spec.loader.exec_module(x);d=x.d
PRE=S/'GENERATED_FIXTURE_CLEANUP_PRECHARGE.json'
d.J=S/'V2230_REMOTE_OPERATIONS.jsonl';d.PROOF=S/'V2230_STORAGE_BARRIER_CHECKPOINT.json'
TAG='phase-v2230-closed-synthetic-fixture-cleanup-20261129'
pre=json.loads(PRE.read_bytes());d.START=time.monotonic()-(time.time()-pre['created_unix'])

def budget(extra=0):
    used=sum(int(subprocess.check_output(['du','-sx','-B1',str(p)],timeout=10).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
    assert used+extra<=pre['joint_before']+pre['maximum_added_allocated']<2097152
    assert time.monotonic()-d.START<900
d.budget=budget;x.budget=budget

class StripAuthRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        nxt=super().redirect_request(req,fp,code,msg,headers,newurl)
        if nxt is not None:nxt.remove_header('Authorization')
        return nxt

original_gh=d.gh;TOKEN=None
def api(args,**kw):
    global TOKEN
    if kw.get('mutation'):return original_gh(args,**kw)
    budget();assert args[0]=='api'and d.sha(d.GH.read_bytes())==d.TOOL
    headers={'User-Agent':'phase-finite-HTTP1','Accept':'application/vnd.github+json'};route=None;i=1
    while i<len(args):
        if args[i]=='-H':
            key,value=args[i+1].split(':',1);headers[key]=value.strip();i+=2
        else:assert route is None;route=args[i];i+=1
    assert route and route.startswith('repos/'+d.REPO+'/')
    if TOKEN is None:TOKEN=subprocess.check_output([str(d.GH),'auth','token'],stderr=subprocess.PIPE,timeout=10).decode().strip()
    headers['Authorization']='Bearer '+TOKEN
    request=urllib.request.Request('https://api.github.com/'+route,headers=headers)
    with urllib.request.build_opener(StripAuthRedirect()).open(request,timeout=45)as response:raw=response.read(2097153)
    assert len(raw)<=2097152
    return raw
d.gh=api

def execute():
    assert os.sched_getaffinity(0)=={5}and not d.J.exists()and not d.PROOF.exists()
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    assert not d.call(['git','diff','--cached','--name-only']).strip()
    parent=d.call(['git','rev-parse','HEAD']).decode().strip();assert parent=='85f54920c5cd22080b95c227d8df0edb2d08c47e'
    names=sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]+[str(PRE.relative_to(R))])
    rows=[];store={}
    for name in names:
        p=R/name;assert p.is_file()and not p.is_symlink();raw=p.read_bytes();store[name]=raw
        rows.append(dict(path=name,bytes=len(raw),sha256=d.sha(raw)))
    fixture=S/'V2203_STATE_FIXTURE';st=fixture.stat();parent_identity=(st.st_dev,st.st_ino)
    assert {p.name for p in fixture.iterdir()}=={Path(row['path']).name for row in pre['candidates']}
    for row in pre['candidates']:assert d.sha((R/row['path']).read_bytes())==row['sha256']
    d.call(['git','add','-f','--',*names],mutation='stage_V2230')
    d.call(['git','-c','gc.auto=0','commit','-m','Back up and clean explicitly synthetic closed state fixture'],mutation='commit_V2230')
    head=d.call(['git','rev-parse','HEAD']).decode().strip()
    d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='unique_push_V2230')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    for row in rows:
        oid=d.call(['git','rev-parse',head+':'+row['path']]).decode().strip()
        blob=json.loads(api(['api','repos/'+d.REPO+'/git/blobs/'+oid]))
        import base64
        raw=base64.b64decode(blob['content']);assert blob['encoding']=='base64'and blob['sha']==oid and len(raw)==row['bytes']and d.sha(raw)==row['sha256']
        row['actual_remote_git_blob_oid']=oid
    git_count=len(rows)
    for name in [row['path']for row in pre['candidates']]+[pre['old_synthetic_result_path']]:
        p=R/name;assert p.is_file()and not p.is_symlink();raw=p.read_bytes();store[name]=raw
        rows.append(dict(path=name,bytes=len(raw),sha256=d.sha(raw),Release_only_explicit_synthetic_fixture_or_retained_result=True))
    buf=io.BytesIO()
    with gzip.GzipFile(fileobj=buf,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as tar:
            for row in rows:
                m=tarfile.TarInfo(row['path']);m.size=row['bytes'];m.mode=0o644;m.mtime=0;tar.addfile(m,io.BytesIO(store[row['path']]))
    archive=buf.getvalue();d.check(archive,rows)
    index=dict(scope='V2230_SYNTHETIC_TEST_CACHE_NOT_ACTUAL_SOURCE_ONCE_OWNER_OR_REVIEW',commit=head,parent=parent,files=rows,archive=dict(name='CLOSED_SYNTHETIC_FIXTURE.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    try:api(['api','repos/'+d.REPO+'/releases/tags/'+TAG])
    except urllib.error.HTTPError as error:assert error.code==404
    else:raise AssertionError('RELEASE_ALREADY_EXISTS_NO_CREATE')
    release=json.loads(api(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2230 closed synthetic fixture cleanup','-f','body=Exact backup of five explicitly synthetic C2203 state-test files, original readout and cleanup manifest. No actual Source/runtime once, owner, Review, input or anchor removed. All remote member/index bytes checked before unlink. No test rerun, model, physics, replay, audit, formal task or global credit. Late closure LOCAL.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create_V2230_release',timeout=30))
    assets=[]
    for name,raw,ctype in [('CLOSED_SYNTHETIC_FIXTURE.tar.gz',archive,'application/gzip'),('CLOSED_SYNTHETIC_FIXTURE.INDEX.json',rawindex,'application/json')]:
        asset,remote=x.upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=asset['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/row['path']).read_bytes())==row['sha256']for row in rows)
    removed=0
    for row in pre['candidates']:
        p=R/row['path'];assert p.parent==fixture and not p.is_symlink();st=p.stat()
        assert (st.st_size,st.st_blocks*512,st.st_mtime_ns,st.st_dev,st.st_ino,st.st_nlink)==tuple(row[k]for k in ['bytes','allocated','mtime_ns','device','inode','nlink'])
        assert d.sha(p.read_bytes())==row['sha256'];p.unlink();removed+=st.st_blocks*512
    assert not fixture.is_symlink()and not list(fixture.iterdir());st=fixture.stat();assert(st.st_dev,st.st_ino)==parent_identity
    fixture.rmdir();removed+=st.st_blocks*512
    d.put(d.PROOF,dict(passed=True,commit=head,parent=parent,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=git_count,release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,exact_synthetic_file_cleanup=pre['candidates'],synthetic_file_and_empty_parent_allocated_removed=removed,bootstrap_empty_dirs_allocated_removed=sum(v['allocated']for v in pre['bootstrap_empty_directories_removed']),no_actual_once_owner_review_input_anchor_removed=True,old_synthetic_source_result_retained=True,source_chain56_and_original702_exclude_candidates=True,RAM_transport_no_disk_archive_index=True,new_global_credit=0,original_Source_NN_model_render_physics_replay_audit=0,physical_authorized=False,original_jobs_running=False,common120=dict(closed=72,whole=7,valid=53,technical=12,unexecuted=48),mechanism20_whole=8,new8_executed=0,mechanism_gain=False,REVIEW_exact=True,both_locks_held=True,late_closure_current_handoff_LOCAL=True,next='Complete driver-bound all-exception fullstate/contact capture, original source-bound replay/auditor and all-in capacity before physical admission',created_unix=time.time()))
    print(json.dumps(dict(passed=True,commit=head,release_url=release['html_url'],allocated_removed=removed)))

if __name__=='__main__':
    handles=[]
    try:
        for name in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/name).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);handles.append(f)
        execute()
    except BaseException as error:
        d.log(dict(error=repr(error),no_blind_retry=True));print(json.dumps(dict(passed=False,first_error=repr(error))));raise SystemExit(1)
    finally:
        for f in handles:f.close()
