"""One source/unit/saved-record reporting closure, no model or input deletion."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time,urllib.error
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('V2248_reused_IO',R/'experiments/v2230_closed_synthetic_fixture_cleanup/deliver.py')
x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
PRE=S/'PLANNED_EXCEPTION_FILESYSTEM_PRECHARGE.json';pre=json.loads(PRE.read_bytes())
RESULT=S/'PLANNED_EXCEPTION_FILESYSTEM.json'
FIX=R/'runs/v2248_planned_exception_filesystem'
d.J=S/'V2248_REMOTE_OPERATIONS.jsonl';d.PROOF=S/'V2248_STORAGE_BARRIER_CHECKPOINT.json'
d.START=time.monotonic()-(time.time()-pre['created_unix'])
TAG='phase-v2248-planned-exception-filesystem-20261129'
PARENT='1c77d8598099b34b51cbf1785deed370bfb61c04'

def used():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)],timeout=10).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
    assert used()+extra<=pre['joint_before']+pre['maximum_added_allocated']<2097152
    assert time.monotonic()-d.START<900
d.budget=budget;x.budget=budget;x.x.budget=budget
original_api=x.api
os.environ['GODEBUG']='http2client=0'
def api(args,**kw):
    if kw.get('mutation'):return original_api(args,**kw)
    budget()
    q=subprocess.run([str(d.GH),*args],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'))
    d.log(dict(actual_readonly_HTTP1_rc=q.returncode,stdout_sha256=d.sha(q.stdout),stderr_sha256=d.sha(q.stderr)))
    assert q.returncode==0 and len(q.stdout)<=2097152,'READ_ONLY_HTTP1_FAILED'
    return q.stdout
d.gh=api

def status_not_frozen_input():
    name=str((S/'LATEST_HANDOFF.md').relative_to(R))
    eligibility=json.loads((S/'HISTORICAL_DUPLICATE_ELIGIBILITY_PRECHARGE.json').read_bytes())
    for path,h in eligibility['source_chain_SHA256'].items():
        raw=(R/path).read_bytes();assert d.sha(raw)==h and name not in raw.decode().replace('\\/','/')
    assert name.encode()not in gzip.decompress((R/'runs/v2181_combined_close_reservation/CLOSED_BAND_INVENTORY.json.gz').read_bytes())


def prepare():
    assert not d.J.exists()and not d.PROOF.exists()
    assert not d.call(['git','diff','--cached','--name-only']).strip()
    assert d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
    assert json.loads(RESULT.read_bytes())['filesystem_checks_passed']
    result=json.loads(RESULT.read_bytes());assert 'fixture_directories'not in result
    directories=[]
    for p in [FIX,*sorted(v for v in FIX.rglob('*')if v.is_dir())]:
        assert not p.is_symlink();st=p.stat();directories.append(dict(path=str(p.relative_to(R)),device=st.st_dev,inode=st.st_ino))
    result['fixture_directories']=directories;result['directory_snapshot_host_after_child_before_Git']=True
    payload=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(payload)<=16384
    with RESULT.open('wb')as f:f.write(payload);f.flush();os.fsync(f.fileno())
    names=sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md','.json'}]+[str(PRE.relative_to(R)),str(RESULT.relative_to(R))])
    d.call(['git','add','-f','--',*names],mutation='stage_V2248')
    d.call(['git','-c','gc.auto=0','commit','-m','Exercise complete five-file exceptional writer with original quota and actual fsync bit readback'],mutation='commit_V2248')
    head=d.call(['git','rev-parse','HEAD']).decode().strip()
    d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='unique_push_V2248')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in names])))

def finish():
    assert not d.PROOF.exists();budget()
    events=[json.loads(v)for v in d.J.read_text().splitlines()]
    assert sum(v.get('claim')=='unique_push_V2248'for v in events)==1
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
    handoff=S/'LATEST_HANDOFF.md';history=handoff.read_bytes();history_stat=handoff.stat()
    history_name=str(handoff.relative_to(R));store[history_name]=history;rows.append(dict(path=history_name,bytes=len(history),sha256=d.sha(history),Release_only_complete_mutable_handoff_preimage=True))
    extra=set(result['source_SHA256'])|set(result['input_SHA256'])|{v['path']for v in result['fixture_cleanup_manifest']}
    extra|={'experiments/v2247_planned_exception_channel/channel.py','experiments/v2234_contact_writer_join/writer.py','experiments/v2232_reserved_writer_filesystem/cumulative_sink.py','experiments/v2231_all_exception_capture/reserved_sink.py','experiments/v2233_raw_contact_diagnostics/metadata_bits.py','experiments/v2242_current_census_binding/census.py','experiments/v2151_psf_wrapper_identity_binding/granted_quota.py','experiments/v2151_psf_wrapper_identity_binding/base_quota.py','experiments/v1436_pathlib_control_rename/bounded_io.py','runs/v2152_weekend_research_program/CAPACITY_AFTER_V2226_EXACT_CLEANUP.json','runs/v2152_weekend_research_program/V2226_STORAGE_BARRIER_CHECKPOINT.json'}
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
    index=dict(scope='V2248_CONDITIONAL_PLANNED_EXCEPTION_FILESYSTEM_NOT_PHYSICAL_QUALIFICATION',commit=head,parent=PARENT,files=rows,archive=dict(name='PLANNED_EXCEPTION_FILESYSTEM.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2248 complete exceptional writer filesystem exercise','-f','body=One actual CPU5 original Phase namespace IO child, all persistent paths readonly except one newly precharged exact fixture root. Fresh702 inventory5linktexts plus closure proofs verified before root creation. Actual original quota current immutable-ledger census and manually expired normal grant, no CPU2 prepare or original Source/model/NLP/native/replay/audit. Same original typed JSON six-field NPZ. Large synthetic 68900 contacts in three buffers and appended frame, near-bound catalog/error text. Original failed NPZ plus three available-state NPZ and metadata all actual fsync and exact shape dtype bits readback. Separate small UNKNOWN profile refuses original file before opening and keeps missing immediate state. Not a physical trajectory, reachable contacts or production catalog/error bound proof. Every actual archive block member whole index SHA verified before exact owned fixture cleanup. No global credit, baseline or user caps change. Late closure LOCAL.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create_V2248_release',timeout=30))
    assets=[]
    for name,raw,ctype in [('PLANNED_EXCEPTION_FILESYSTEM.tar.gz',archive,'application/gzip'),('PLANNED_EXCEPTION_FILESYSTEM.INDEX.json',rawindex,'application/json')]:
        a,remote=x.x.upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/v['path']).read_bytes())==v['sha256']for v in rows)
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    expected={v['path']for v in result['fixture_cleanup_manifest']}|{v['path']for v in result['fixture_directories']}
    actual={str(p.relative_to(R))for p in [FIX,*FIX.rglob('*')]};assert actual==expected
    for row in result['fixture_directories']:
        p=R/row['path'];assert not p.is_symlink();st=p.stat();assert(st.st_dev,st.st_ino)==(row['device'],row['inode'])
    removed=0
    for row in result['fixture_cleanup_manifest']:
        p=R/row['path'];assert p.is_relative_to(FIX)and not p.is_symlink();st=p.stat()
        assert(st.st_size,st.st_blocks*512,st.st_mtime_ns,st.st_dev,st.st_ino,st.st_nlink)==tuple(row[k]for k in ['bytes','allocated','mtime_ns','device','inode','nlink'])
        assert d.sha(p.read_bytes())==row['sha256'];p.unlink();removed+=st.st_blocks*512
    for row in sorted(result['fixture_directories'],key=lambda v:len(v['path']),reverse=True):
        p=R/row['path'];assert not p.is_symlink()and not list(p.iterdir());st=p.stat();assert(st.st_dev,st.st_ino)==(row['device'],row['inode']);p.rmdir();removed+=st.st_blocks*512
    assert not FIX.exists()
    metadata_saved=0
    d.put(d.PROOF,dict(passed=True,commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=git_count,release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,original_inputs_sources_anchors_retained=True,eligible_transport_cleanup=0,RAM_archive_index_only=True,new_global_credit=0,original_baseline_unchanged=14873092096,V2226_unique_credit_not_recounted=True,filesystem_checks_passed=True,actual_original_quota_current_census=True,actual_original_failed_and_three_snapshots_and_metadata_durable=True,small_UNKNOWN_original_file_refused_before_open=True,unknown_missing_immediate_not_fabricated=True,fresh_inventory=result['fresh_inventory'],own_fixture_files_and_dirs_allocated_removed=removed,exact_fixture_cleanup_manifest_SHA256=d.sha(RESULT.read_bytes()),source_catalog_error_model_bounds_qualified=False,whole_normal_failure_context_qualified=False,no_mujoco_import_or_native_model_load=True,complete_contact_capacity_proven=False,live_context_dependencies_fullcapacity_Source_independent_replay_auditor_qualified=False,original_Source_vehicle_factory_model_NN_renderer_physics_replay_scientific_audit_calls=0,original_jobs_running=False,physical_authorized=False,common120=dict(closed=72,whole=7,valid=53,technical=12,unexecuted=48),mechanism20_whole=8,new8_executed=0,mechanism_gain=False,REVIEW_exact=True,both_locks_held=True,late_closure_current_handoff_LOCAL=True,next='Actual full same-format filesystem IO is now exercised. Complete production catalog/error/model source bounds, original32 driver/context/normal recorder and original replay-independent auditor before new Source/model. Do not rerun this IO scope or treat synthetic reachability as physical evidence.',created_unix=time.time()))
    print(json.dumps(dict(passed=True,release_url=release['html_url'],joint=used())))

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
