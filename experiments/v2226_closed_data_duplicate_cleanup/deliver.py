"""Fresh old-archive readback, publish exact cleanup manifest, then unlink."""
import base64,fcntl,gzip,hashlib,importlib.util,io,json,os,subprocess,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('v2226_pure_IO',R/'experiments/v2223_common_union_producer/deliver.py')
d=importlib.util.module_from_spec(sp);sp.loader.exec_module(d)
d.J=S/'V2226_REMOTE_OPERATIONS.jsonl';d.INDEX=S/'V2226_REMOTE_INDEX.json.gz';d.PROOF=S/'V2226_STORAGE_BARRIER_CHECKPOINT.json'
PRE=S/'HISTORICAL_DUPLICATE_ELIGIBILITY_PRECHARGE.json'
EVIDENCE=S/'V2226_OLD_ARCHIVE_ACTUAL_READBACK.json'
TAG='phase-v2226-closed-data-duplicate-cleanup-20261128'
original_start=json.loads(PRE.read_bytes())['created_unix']
d.START=time.monotonic()-(time.time()-original_start)

def budget(extra=0):
    pre=json.loads(PRE.read_bytes())
    used=sum(int(subprocess.check_output(['du','-sx','-B1',str(p)],timeout=10).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
    assert used+extra<=pre['joint_before']+pre['maximum_added_allocated']<=2097152
    assert time.monotonic()-d.START<900
d.budget=budget

def read_json(args):
    try:return json.loads(d.gh(args))
    except AssertionError as e:
        assert 'EOF'in str(e);d.log(dict(read_only_EOF_once=True))
        return json.loads(d.gh(args))

def remote_asset(asset):
    budget();assert d.sha(d.GH.read_bytes())==d.TOOL
    args=[str(d.GH),'api','-H','Accept: application/octet-stream','repos/'+d.REPO+'/releases/assets/'+str(asset['id'])]
    q=subprocess.run(args,cwd=R,capture_output=True,timeout=90,env=dict(os.environ,GODEBUG='http2client=0'))
    if q.returncode and b'EOF'in q.stderr:
        d.log(dict(read_only_asset_EOF_once=True,asset_id=asset['id']))
        q=subprocess.run(args,cwd=R,capture_output=True,timeout=90,env=dict(os.environ,GODEBUG='http2client=0'))
    assert q.returncode==0 and len(q.stdout)==asset['size']<=40*1048576,'ACTUAL_ASSET_READ_FAILED'
    assert len(q.stderr)<=65536
    d.log(dict(read_only_asset_returned=asset['id'],bytes=len(q.stdout),sha256=d.sha(q.stdout)))
    return q.stdout

def identity(p):
    assert p.is_file()and not p.is_symlink();st=p.stat()
    return dict(path=str(p.relative_to(R)),bytes=st.st_size,allocated=st.st_blocks*512,sha256=d.sha(p.read_bytes()),mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino,nlink=st.st_nlink)

def check_candidates(pre):
    for row in pre['candidates']:
        expected={k:row[k]for k in ['path','bytes','allocated','sha256','mtime_ns','device','inode','nlink']}
        assert identity(R/row['path'])==expected
    for key in ['retained_current_source_anchor','retained_historical_canonical_copy']:
        row=pre[key];assert d.sha((R/row['path']).read_bytes())==row['sha256']
    for name,h in pre['source_chain_SHA256'].items():assert d.sha((R/name).read_bytes())==h
    for name,h in pre['pinned_closure_proofs'].items():assert d.sha((R/name).read_bytes())==h

def old_readback(pre):
    index_path=R/'runs/v1645_formal_runtime_recovery/phase_01__full/ARCHIVE_INDEX.json'
    localindex=index_path.read_bytes();index=json.loads(localindex)
    release=read_json(['api','repos/'+d.REPO+'/releases/tags/phase-v1643-phase-01-full-runtime-20261123'])
    assert release['id']==454796459
    assets={a['name']:a for a in release['assets']}
    got=remote_asset(assets['ARCHIVE_INDEX.json']);assert got==localindex,'OLD_REMOTE_INDEX_DIFF'
    parts=[];proof=[]
    for row in index['parts']:
        asset=assets[row['name']];assert asset['size']==row['bytes']
        raw=remote_asset(asset);assert d.sha(raw)==row['sha256'],'OLD_PART_SHA:'+row['name'];parts.append(raw)
        proof.append(dict(id=asset['id'],name=asset['name'],bytes=len(raw),sha256=d.sha(raw)))
    archive=b''.join(parts);del parts
    assert len(archive)==index['archive_bytes']and d.sha(archive)==index['archive_sha256'],'OLD_WHOLE_SHA'
    # Old archive has ONE indexed symlink. Verify its exact link text without
    # opening/following it; all regular members retain full SHA/size checks.
    wanted={row['path']:row for row in index['files']};seen=set();links=0;regular=0
    assert len(wanted)==len(index['files'])
    with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz')as t:
        for member in t:
            assert member.name in wanted and member.name not in seen,'OLD_UNKNOWN_OR_DUPLICATE_MEMBER'
            row=wanted[member.name]
            if 'symlink'in row:
                assert member.issym()and member.linkname==row['symlink'],'OLD_LINK_TEXT_CHANGED'
                links+=1
            else:
                assert member.isfile()and member.size==row['bytes'],'OLD_REGULAR_SIZE'
                stream=t.extractfile(member);h=hashlib.sha256()
                for block in iter(lambda:stream.read(1048576),b''):h.update(block)
                assert h.hexdigest()==row['sha256'],'OLD_REGULAR_SHA:'+member.name
                regular+=1
            seen.add(member.name)
    assert seen==set(wanted)and regular==85 and links==1
    del archive
    canon=pre['retained_historical_canonical_copy']
    match=[r for r in index['files']if r['path']==canon['path']]
    assert len(match)==1 and match[0]['sha256']==canon['sha256']
    result=dict(scope='FRESH_OLD_ARCHIVE_READBACK_ONLY_FOR_NEW_DUPLICATE_CLEANUP_NOT_SCIENTIFIC_REAUDIT',passed=True,old_release_id=release['id'],old_release_url=release['html_url'],old_index_path=str(index_path.relative_to(R)),old_index_sha256=d.sha(localindex),old_archive_bytes=index['archive_bytes'],old_archive_sha256=index['archive_sha256'],parts=proof,actual_all_member_count=len(index['files']),actual_regular_SHA_count=regular,actual_exact_symlink_text_count=links,symlinks_not_followed=True,actual_index_whole_block_member_SHA=True,verified_restore_member=match[0],cleanup_candidates=pre['candidates'],retained_current_source_anchor=pre['retained_current_source_anchor'],retained_historical_canonical_copy=canon,latest_source_chain_members=pre['source_chain_members'],all_candidates_not_current_input_or_source_anchor=True,all_closed_old_round_raw_trajectories_journals_contacts_results_retained=True,models_Source_replay_scientific_audit=0,old_release_modified_or_resealed=False,new_credit_or_deletion_yet=0,created_unix=time.time())
    d.put(EVIDENCE,result)
    return result

def upload(release,name,raw,ctype):
    fd=os.memfd_create('phase_V2226_transport',0)
    try:
        with os.fdopen(os.dup(fd),'wb')as f:f.write(raw);f.flush()
        os.lseek(fd,0,os.SEEK_SET);assert os.fstat(fd).st_size==len(raw)
        budget();d.log(dict(claim='upload_'+name,bytes=len(raw)))
        url=release['upload_url'].split('{')[0]+'?name='+name
        q=subprocess.run([str(d.GH),'api','--method','POST',url,'-H','Content-Type: '+ctype,'-H','Content-Length: '+str(len(raw)),'--input','/proc/self/fd/'+str(fd)],cwd=R,capture_output=True,timeout=60,pass_fds=(fd,),env=dict(os.environ,GODEBUG='http2client=0'))
        d.log(dict(returned='upload_'+name,rc=q.returncode,stdout_sha256=d.sha(q.stdout),stderr_sha256=d.sha(q.stderr)))
        if q.returncode==0:a=json.loads(q.stdout)
        else:
            assets=read_json(['api','repos/'+d.REPO+'/releases/'+str(release['id'])+'/assets?per_page=100'])
            matches=[v for v in assets if v['name']==name];assert len(matches)==1,'UPLOAD_UNRESOLVED_NO_RETRY';a=matches[0]
        assert a['size']==len(raw)and a['name']==name
        got=remote_asset(a);assert d.sha(got)==d.sha(raw)
        return a,got
    finally:os.close(fd)

def execute():
    assert os.sched_getaffinity(0)=={5}and not any(p.exists()for p in [d.INDEX,d.PROOF,EVIDENCE])
    saved=[json.loads(v)for v in d.J.read_text().splitlines()];assert not any('claim'in v for v in saved)and saved[-1]['first_error']=="AssertionError('OLD_ARCHIVE_MEMBER_OR_ENTRY_CHECK')"
    d.log(dict(read_only_link_schema_correction_from_actual_old_index_and_original_verifier=True,original_clock_not_reset=True))
    pre=json.loads(PRE.read_bytes());check_candidates(pre)
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    evidence=old_readback(pre)
    assert not d.call(['git','diff','--cached','--name-only']).strip()
    parent=d.call(['git','rev-parse','HEAD']).decode().strip();assert parent=='f24fa2035e0422bc020a0b855bdee814a57d7cd9'
    names=sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]+[str(PRE.relative_to(R)),str(EVIDENCE.relative_to(R))])
    store={};rows=[]
    for n in names:
        p=R/n;assert p.is_file()and not p.is_symlink();raw=p.read_bytes();raw.decode();store[n]=raw;rows.append(dict(path=n,bytes=len(raw),sha256=d.sha(raw)))
    d.call(['git','add','-f','--',*names],mutation='stage_V2226')
    d.call(['git','-c','gc.auto=0','commit','-m','Verify closed historical byte duplicates before exact cleanup'],mutation='commit_V2226')
    head=d.call(['git','rev-parse','HEAD']).decode().strip()
    d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='unique_push_V2226')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    for row in rows:
        oid=d.call(['git','rev-parse',head+':'+row['path']]).decode().strip();blob=read_json(['api','repos/'+d.REPO+'/git/blobs/'+oid])
        raw=base64.b64decode(blob['content']);assert blob['encoding']=='base64'and blob['sha']==oid and len(raw)==blob['size']==row['bytes']and d.sha(raw)==row['sha256'];row['actual_remote_git_blob_oid']=oid
    buf=io.BytesIO()
    with gzip.GzipFile(fileobj=buf,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as t:
            for row in rows:
                m=tarfile.TarInfo(row['path']);m.size=row['bytes'];m.mtime=0;m.mode=0o644;t.addfile(m,io.BytesIO(store[row['path']]))
    archive=buf.getvalue();d.check(archive,rows)
    index=dict(scope='NEW_CLOSED_DUPLICATE_CLEANUP_PROVENANCE_NOT_OLD_RESEAL',commit=head,parent=parent,files=rows,archive=dict(name='EXACT_DUPLICATE_CLEANUP.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))],restore_member=evidence['verified_restore_member'],old_release_url=evidence['old_release_url'])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    packed=gzip.compress(rawindex,mtime=0);assert len(packed)<=4096;budget(4096)
    with d.INDEX.open('xb')as f:f.write(packed);f.flush();os.fsync(f.fileno())
    lookup=subprocess.run([str(d.GH),'api','repos/'+d.REPO+'/releases/tags/'+TAG],cwd=R,capture_output=True,timeout=30)
    assert lookup.returncode!=0 and b'404'in lookup.stderr,'TAG_NOT_DEFINITELY_ABSENT'
    args=['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2226 verified closed data duplicate cleanup','-f','body=Fresh actual readback of both old archive parts, whole,86members and index for cleanup eligibility; no old Release modification or scientific audit. Six byte-identical closed data copies are not latest source anchors or702inputs; retain current pinned S1089 source and S1643 phase01full canonical copy. Exact unlink only after this provenance archive actual remote verification. All scientific trajectories/results and formal counts preserved. No physical admission. Late closure metadata is LOCAL.','-F','draft=false','-F','prerelease=false','-f','make_latest=false']
    try:release=json.loads(d.gh(args,mutation='create_V2226_release',timeout=30))
    except AssertionError as e:
        assert 'EOF'in str(e)
        q=subprocess.run([str(d.GH),'api','repos/'+d.REPO+'/releases/tags/'+TAG],cwd=R,capture_output=True,timeout=30)
        if q.returncode==0:release=json.loads(q.stdout);assert release['target_commitish']==head
        else:
            assert b'404'in q.stderr,'UNKNOWN_CREATE_NO_RETRY';d.log(dict(create_EOF_reconciled_actual404=True))
            release=json.loads(d.gh(args,mutation='create_after_actual404_V2226',timeout=30))
    assets=[]
    for n,b,ct in [('EXACT_DUPLICATE_CLEANUP.tar.gz',archive,'application/gzip'),('EXACT_DUPLICATE_CLEANUP.INDEX.json',rawindex,'application/json')]:
        a,got=upload(release,n,b,ct)
        if n.endswith('.tar.gz'):d.check(got,rows)
        assets.append(dict(id=a['id'],name=n,bytes=len(got),sha256=d.sha(got)))
    assert all(d.sha((R/row['path']).read_bytes())==row['sha256']for row in rows)
    check_candidates(pre)
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    # All identities are checked before the first unlink and once again at each
    # unlink. The already remote-verified precharge is the exact restore manifest.
    freed=0;deleted=[]
    for row in pre['candidates']:
        expected={k:row[k]for k in ['path','bytes','allocated','sha256','mtime_ns','device','inode','nlink']}
        assert identity(R/row['path'])==expected
        (R/row['path']).unlink();freed+=row['allocated'];deleted.append(row['path'])
        d.log(dict(exact_unlinked=row['path'],allocated=row['allocated']))
    assert len(deleted)==6 and freed==88276992
    for key in ['retained_current_source_anchor','retained_historical_canonical_copy']:
        row=pre[key];assert d.sha((R/row['path']).read_bytes())==row['sha256']
    d.put(d.PROOF,dict(passed=True,scope=index['scope'],commit=head,parent=parent,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(rows),release_members=len(rows),archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),compressed_index_sha256=d.sha(packed),actual_remote_block_member_whole_index_SHA=True,assets=assets,old_archive_fresh_readback_path=str(EVIDENCE.relative_to(R)),old_archive_fresh_readback_sha256=d.sha(EVIDENCE.read_bytes()),old_parts_whole_all86members_index_actual_SHA=True,exact_candidate_manifest_path=str(PRE.relative_to(R)),exact_candidate_manifest_sha256=d.sha(PRE.read_bytes()),exact_deleted_paths=deleted,new_unique_verified_duplicate_credit_bytes=freed,original_121692160_and_other_credits_not_recounted=True,original_baseline_unchanged=14873092096,global_cap_unchanged=16106127360,all_current_source_anchors_and702_inputs_retained=True,canonical_source_copy_retained=True,old_scientific_trajectories_contacts_journals_results_retained=True,old_release_modified_or_resealed=False,sized_RAM_transport_no_disk_archives=True,original_Source_models_NN_renderer_physics_replay_scientific_audit=0,common120=dict(closed=72,whole=7,valid=53,technical=12,unexecuted=48),mechanism20_whole=8,new8_executed=0,mechanism_gain=False,physical_launch_authorized=False,original_jobs_running=False,REVIEW_exact=True,both_locks_held=True,barrier_checkpoint_LOCAL_after_archive=True,next='New exact duplicate credit only. A new complete original-writer lifecycle/contact capacity, live camera/common driver, real source closure and independent qualification are still needed; V2183/old scopes remain closed.',created_unix=time.time()))
    print(json.dumps(dict(passed=True,release_url=release['html_url'],exact_duplicates_removed=6,new_unique_allocated_credit=freed)))

if __name__=='__main__':
    handles=[]
    try:
        for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);handles.append(f)
        execute()
    except BaseException as e:
        try:d.log(dict(first_error=repr(e),no_blind_retry=True,do_not_claim_credit_without_complete_barrier=True))
        except BaseException:pass
        print(json.dumps(dict(passed=False,first_error=repr(e))));raise SystemExit(1)
    finally:
        for f in handles:f.close()
