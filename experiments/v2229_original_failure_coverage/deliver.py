"""New independent reporting round; use previously exercised sized-RAM IO."""
import base64,fcntl,gzip,hashlib,importlib.util,io,json,os,subprocess,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2]
S=R/'runs/v2152_weekend_research_program'
C=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('v2229_reused_pure_IO',R/'experiments/v2223_common_union_producer/deliver.py')
d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
d.J=S/'V2229_REMOTE_OPERATIONS.jsonl';d.PROOF=S/'V2229_STORAGE_BARRIER_CHECKPOINT.json';d.INDEX=S/'V2229_REMOTE_INDEX.json.gz'
TAG='phase-v2229-failed-native-source-coverage-20261129'

def budget(extra=0):
    pre=json.loads((S/'FAILED_NATIVE_SOURCE_COVERAGE_PRECHARGE.json').read_bytes())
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
    fd=os.memfd_create('phase_V2229_transport',0)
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
    parent=d.call(['git','rev-parse','HEAD']).decode().strip();assert parent=='b748ac12f7197c09782831d14368adfdb00c6d0c'
    names=[str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]
    names += [str((S/n).relative_to(R))for n in ['FAILED_NATIVE_SOURCE_COVERAGE_PRECHARGE.json','FAILED_NATIVE_SOURCE_COVERAGE.json']]
    store={};rows=[]
    for n in sorted(names):
        p=R/n;assert p.is_file()and not p.is_symlink();raw=p.read_bytes();raw.decode();assert len(raw)<=2097152
        store[n]=raw;rows.append(dict(path=n,bytes=len(raw),sha256=d.sha(raw)))
    d.call(['git','add','-f','--',*sorted(names)],mutation='stage_V2229')
    d.call(['git','-c','gc.auto=0','commit','-m','Identify original post-native exception capture gaps before reservation design'],mutation='commit_V2229')
    head=d.call(['git','rev-parse','HEAD']).decode().strip()
    d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='unique_push_V2229')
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
    index=dict(scope='V2229_SOURCE_REACHABILITY_NOT_RUNTIME_SCIENTIFIC_QUALIFICATION_OR_OBSERVED_FAULT',commit=head,parent=parent,files=rows,archive=dict(name='FAILED_NATIVE_SOURCE_COVERAGE.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    packed=gzip.compress(rawindex,mtime=0);assert len(packed)<=4096;budget()
    # Exact index retained on remote only; no new local persistent index copy.
    lookup=subprocess.run([str(d.GH),'api','repos/'+d.REPO+'/releases/tags/'+TAG],cwd=R,capture_output=True,timeout=30)
    assert lookup.returncode!=0 and b'404'in lookup.stderr,'TAG_NOT_DEFINITELY_ABSENT'
    creation=['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2229 original exception source coverage','-f','body=One source-only readout identifies seven operation families outside the original check-exception failed-NPZ writer. This is source reachability, not observed fault incidence or runtime branch coverage. Reserving only that filename is insufficient; immediate driver-bound full-state and contact capture for every exception remains required. No original imports, Source, model, plant, replay or audit. Formal48 unexecuted. Inputs and anchors retained; late closure metadata LOCAL.','-F','draft=false','-F','prerelease=false','-f','make_latest=false']
    try:release=json.loads(d.gh(creation,mutation='create_V2229_release',timeout=30))
    except AssertionError as e:
        assert 'EOF'in str(e)
        q=subprocess.run([str(d.GH),'api','repos/'+d.REPO+'/releases/tags/'+TAG],cwd=R,capture_output=True,timeout=30)
        if q.returncode==0:release=json.loads(q.stdout);assert release['target_commitish']==head
        else:
            assert b'404'in q.stderr,'UNKNOWN_CREATE_NO_RETRY'
            d.log(dict(create_EOF_reconciled_tag_actual404=True))
            release=json.loads(d.gh(creation,mutation='create_after_definite404_V2229',timeout=30))
    assets=[]
    for name,raw,ctype in [('FAILED_NATIVE_SOURCE_COVERAGE.tar.gz',archive,'application/gzip'),('FAILED_NATIVE_SOURCE_COVERAGE.INDEX.json',rawindex,'application/json')]:
        a,remote=upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/r['path']).read_bytes())==r['sha256']for r in rows)
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    d.put(d.PROOF,dict(passed=True,commit=head,parent=parent,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(rows),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),compressed_index_sha256=d.sha(packed),assets=assets,sized_RAM_transport_no_disk_archive=True,temporary_disk_transport_copies=0,eligible_local_transport_duplicates=0,new_global_credit=0,original_inputs_sources_anchors_retained=True,original_Source_model_NN_renderer_physics_replay_audit=0,REVIEW_exact=True,both_locks_held=True,late_closure_LOCAL_not_in_archive=True,source_readout_complete=True,seven_unprotected_operation_families_not_observed_failures=True,reserving_existing_failure_filename_alone_sufficient=False,driver_bound_all_exception_fullstate_contact_capture_and_replay_auditor_qualified=False,original_jobs_running=False,common120=dict(closed=72,whole=7,valid=53,technical=12,unexecuted=48),mechanism20_whole=8,new8_executed=0,mechanism_gain=False,V2226_credit_88276992_retained_once=True,prospective_root_room_bytes=128090112,next='Immediate driver-bound all-exception fullstate and contact capture, preserve original errors and unknown native work, complete source-bound replay/audit and capacity before new qualification.',created_unix=time.time()))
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
