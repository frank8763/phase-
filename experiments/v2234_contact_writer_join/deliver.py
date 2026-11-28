"""One selected reporting push and verified owned-fixture cleanup, no model."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time,urllib.error
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('V2234_reused_IO',R/'experiments/v2230_closed_synthetic_fixture_cleanup/deliver.py')
x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
PRE=S/'CONTACT_WRITER_JOIN_PRECHARGE.json';pre=json.loads(PRE.read_bytes())
RESULT=S/'CONTACT_WRITER_JOIN_FILESYSTEM.json';FIX=S/'V2234_CONTACT_WRITER_FIXTURE'
d.J=S/'V2234_REMOTE_OPERATIONS.jsonl';d.PROOF=S/'V2234_STORAGE_BARRIER_CHECKPOINT.json'
d.START=time.monotonic()-(time.time()-pre['created_unix'])
TAG='phase-v2234-contact-writer-join-20261129'
PARENT='60c250b7a6326364d3c87423b853df1db801d679'

def used():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)],timeout=10).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
    assert used()+extra<=pre['joint_before']+pre['maximum_added_allocated']<2097152
    assert time.monotonic()-d.START<900
d.budget=budget;x.budget=budget;x.x.budget=budget
original_api=x.api
def api(args,**kw):
    if kw.get('mutation'):return original_api(args,**kw)
    for attempt in range(3):
        try:return original_api(args,**kw)
        except urllib.error.URLError as error:
            d.log(dict(read_only_SSL_attempt=attempt+1,error=repr(error)))
            assert 'EOF'in str(error)
    raise AssertionError('FINITE_ASSET_READ_RECOVERY_EXHAUSTED')
d.gh=api

def prepare():
    assert not d.J.exists()and not d.PROOF.exists()
    assert not d.call(['git','diff','--cached','--name-only']).strip()
    assert d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
    assert json.loads(RESULT.read_bytes())['filesystem_join_checks_passed']
    names=sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]+[str(PRE.relative_to(R)),str(RESULT.relative_to(R))])
    d.call(['git','add','-f','--',*names],mutation='stage_V2234')
    d.call(['git','-c','gc.auto=0','commit','-m','Join frozen raw contacts and lossless exceptional metadata with actual reserved writer'],mutation='commit_V2234')
    head=d.call(['git','rev-parse','HEAD']).decode().strip()
    d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='unique_push_V2234')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in names])))

def finish():
    assert not d.PROOF.exists();budget()
    events=[json.loads(v)for v in d.J.read_text().splitlines()]
    assert sum(v.get('claim')=='unique_push_V2234'for v in events)==1
    assert not any('create'in str(v.get('claim',''))for v in events)
    supplied=json.loads(sys.argv[2]);assert supplied['tag']==TAG and supplied['connector_actual404']is True
    head=d.call(['git','rev-parse','HEAD']).decode().strip();assert head==supplied['commit']
    assert d.call(['git','rev-parse','HEAD^']).decode().strip()==PARENT
    names=d.call(['git','diff-tree','--no-commit-id','--name-only','-r',head]).decode().splitlines()
    assert set(names)=={v['path']for v in supplied['remote_rows']}
    rows=[];store={}
    for v in supplied['remote_rows']:
        p=R/v['path'];raw=p.read_bytes();assert raw==v['content'].encode()
        oid=d.call(['git','rev-parse',head+':'+v['path']]).decode().strip();assert oid==v['oid']
        store[v['path']]=raw;rows.append(dict(path=v['path'],bytes=len(raw),sha256=d.sha(raw),actual_remote_git_blob_oid=oid,actual_remote_provider='GitHub_connector_fetch_blob'))
    git_count=len(rows);result=json.loads(RESULT.read_bytes())
    extra=set(pre['inputs'])|{v['path']for v in result['fixture_cleanup_manifest']}|set(result['source_SHA256'])
    extra|={'experiments/v2151_psf_wrapper_identity_binding/granted_quota.py','experiments/v2151_psf_wrapper_identity_binding/base_quota.py','runs/v2152_weekend_research_program/CAPACITY_AFTER_V2226_EXACT_CLEANUP.json','runs/v2152_weekend_research_program/V2226_STORAGE_BARRIER_CHECKPOINT.json'}
    for name in sorted(extra-set(store)):
        p=R/name;assert p.is_file()and not p.is_symlink();raw=p.read_bytes();store[name]=raw
        rows.append(dict(path=name,bytes=len(raw),sha256=d.sha(raw),Release_only_IO_fixture_original_input_or_dependency=True))
    d.log(dict(actual_connector_Git_blob_bytes_verified=git_count,tag_actual_connector404=True))
    buf=io.BytesIO()
    with gzip.GzipFile(fileobj=buf,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as tar:
            for row in rows:
                m=tarfile.TarInfo(row['path']);m.size=row['bytes'];m.mode=0o644;m.mtime=0;tar.addfile(m,io.BytesIO(store[row['path']]))
    archive=buf.getvalue();d.check(archive,rows)
    index=dict(scope='V2234_REAL_FILESYSTEM_IO_FIXTURES_NOT_PHYSICAL_SOURCE_OR_FUTURE_CAPACITY_QUALIFICATION',commit=head,parent=PARENT,files=rows,archive=dict(name='CONTACT_WRITER_JOIN.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2234 contact writer filesystem join','-f','body=Actual reserved-filesystem join of frozen catalog/raw contact observer and lossless exceptional metadata. Two explicitly synthetic Python faults on independent saved-NPZ templates: known-returned canonical count gap and inflight unknown. All available state snapshots use unchanged six-field NPZ, no invented missing immediate state or row. Contact NaN/Inf/negativezero bits and catalog provenance survive actual fsync/readback; step faults block further native. Actual original quota hold/new conservative census, manual expired-grant injection, no CPU2 native prepare. No original model, Source, physics, replay, audit or formal task. Future capacity/driver/auditor unqualified. Exact owned-fixture cleanup only after every remote SHA. Late closure LOCAL.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create_V2234_release',timeout=30))
    assets=[]
    for name,raw,ctype in [('CONTACT_WRITER_JOIN.tar.gz',archive,'application/gzip'),('CONTACT_WRITER_JOIN.INDEX.json',rawindex,'application/json')]:
        a,remote=x.x.upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/v['path']).read_bytes())==v['sha256']for v in rows)
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    removed=0
    for row in result['fixture_cleanup_manifest']:
        p=R/row['path'];assert p.is_relative_to(FIX)and not p.is_symlink();st=p.stat()
        assert(st.st_size,st.st_blocks*512,st.st_mtime_ns,st.st_dev,st.st_ino)==tuple(row[k]for k in ['bytes','allocated','mtime_ns','device','inode'])
        assert d.sha(p.read_bytes())==row['sha256'];p.unlink();removed+=st.st_blocks*512
    for p in sorted([v for v in FIX.rglob('*')if v.is_dir()],reverse=True):
        assert not p.is_symlink()and not list(p.iterdir());st=p.stat();p.rmdir();removed+=st.st_blocks*512
    assert not FIX.is_symlink()and not list(FIX.iterdir());st=FIX.stat();FIX.rmdir();removed+=st.st_blocks*512
    d.put(d.PROOF,dict(passed=True,commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=git_count,release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,exact_fixture_cleanup_manifest=str(RESULT.relative_to(R)),exact_fixture_cleanup_manifest_SHA256=d.sha(RESULT.read_bytes()),own_fixture_files_and_empty_dirs_allocated_removed=removed,original_inputs_sources_anchors_retained=True,new_global_credit=0,original_baseline_unchanged=14873092096,V2226_unique_credit_not_recounted=True,filesystem_join_checks_passed=True,actual_quota_hold_with_conservative_census=True,expired_grant_manual_injection_not_native_prepare=True,all_available_NPZ_state_bits_and_typed_metadata_file_directory_fsync_readback=True,frozen_catalog_survives_live_alias_mutation=True,contact_NaN_Inf_negativezero_bits_preserved=True,known_return_countgap_and_unknown_native_not_conflated=True,missing_immediate_snapshot_not_fabricated=True,step_exception_sticky_native_block=True,synthetic_Python_faults_saved_templates_not_original_trajectory_or_contacts=True,future_contact_capacity_collision_freshness_driver_Source_replay_auditor_qualified=False,original_Source_factory_vehicle_model_NN_renderer_physics_replay_scientific_audit_calls=0,original_jobs_running=False,physical_authorized=False,common120=dict(closed=72,whole=7,valid=53,technical=12,unexecuted=48),mechanism20_whole=8,new8_executed=0,mechanism_gain=False,REVIEW_exact=True,both_locks_held=True,late_closure_current_handoff_LOCAL=True,next='Bind original driver/counts/capture-source and independent replay/auditor; full future capacity before Source. All IO/unit positives remain nonphysical.',created_unix=time.time()))
    print(json.dumps(dict(passed=True,release_url=release['html_url'],fixture_allocated_removed=removed,joint=used())))

if __name__=='__main__':
    handles=[]
    try:
        assert os.sched_getaffinity(0)=={5}
        for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);handles.append(f)
        {'prepare':prepare,'finish':finish}[sys.argv[1]]()
    except BaseException as error:
        d.log(dict(error=repr(error),no_blind_retry=True));print(json.dumps(dict(passed=False,error=repr(error))));raise SystemExit(1)
    finally:
        for f in handles:f.close()
