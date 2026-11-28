"""One reporting push; connector Git readback, RAM assets, mutable status update."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time,urllib.error
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('V2231_reused_IO',R/'experiments/v2230_closed_synthetic_fixture_cleanup/deliver.py')
x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
PRE=S/'ALL_EXCEPTION_IMPLEMENTATION_PRECHARGE.json';pre=json.loads(PRE.read_bytes())
d.J=S/'V2231_REMOTE_OPERATIONS.jsonl';d.PROOF=S/'V2231_STORAGE_BARRIER_CHECKPOINT.json'
d.START=time.monotonic()-(time.time()-pre['created_unix'])
TAG='phase-v2231-all-exception-capture-implementation-20261129'

def used():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)],timeout=10).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
    assert used()+extra<=pre['joint_before']+pre['maximum_added_allocated']<2097152
    assert time.monotonic()-d.START<900
d.budget=budget;x.budget=budget;x.x.budget=budget
original_api=x.api
def bounded_api(args,**kw):
    if kw.get('mutation'):return original_api(args,**kw)
    for attempt in range(3):
        try:return original_api(args,**kw)
        except urllib.error.URLError as error:
            d.log(dict(read_only_SSL_attempt=attempt+1,error=repr(error),request_sha256=d.sha(json.dumps(args).encode())))
            assert 'EOF'in str(error)
    raise AssertionError('FINITE_READ_RECOVERY_EXHAUSTED')
d.gh=bounded_api

def status_not_frozen_input():
    name=str((S/'LATEST_HANDOFF.md').relative_to(R))
    eligibility=json.loads((S/'HISTORICAL_DUPLICATE_ELIGIBILITY_PRECHARGE.json').read_bytes())
    for path,h in eligibility['source_chain_SHA256'].items():
        raw=(R/path).read_bytes();assert d.sha(raw)==h and name not in raw.decode().replace('\\/','/')
    inventory=gzip.decompress((R/'runs/v2181_combined_close_reservation/CLOSED_BAND_INVENTORY.json.gz').read_bytes())
    assert name.encode()not in inventory,'MUTABLE_HANDOFF_IS_PINNED_DO_NOT_COMPACT'

def prepare():
    assert not d.J.exists()and not d.PROOF.exists();status_not_frozen_input()
    assert not d.call(['git','diff','--cached','--name-only']).strip()
    parent=d.call(['git','rev-parse','HEAD']).decode().strip();assert parent=='f5a1563391f93dace49cfedc97b6825364a07332'
    assert json.loads((S/'ALL_EXCEPTION_IMPLEMENTATION_UNIT.json').read_bytes())['implementation_checks_passed']
    names=sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]+[str(PRE.relative_to(R)),str((S/'ALL_EXCEPTION_IMPLEMENTATION_UNIT.json').relative_to(R))])
    d.call(['git','add','-f','--',*names],mutation='stage_V2231')
    d.call(['git','-c','gc.auto=0','commit','-m','Implement bounded all-exception capture and preheld failure-write channel'],mutation='commit_V2231')
    head=d.call(['git','rev-parse','HEAD']).decode().strip()
    d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='unique_push_V2231')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in names])))

def finish():
    assert not d.PROOF.exists();budget()
    events=[json.loads(v)for v in d.J.read_text().splitlines()]
    assert sum(v.get('claim')=='unique_push_V2231'for v in events)==1
    assert not any('create'in str(v.get('claim',''))for v in events)
    supplied=json.loads(sys.argv[2]);assert supplied['tag']==TAG and supplied['connector_actual404']is True
    head=d.call(['git','rev-parse','HEAD']).decode().strip();assert head==supplied['commit']
    parent=d.call(['git','rev-parse','HEAD^']).decode().strip();assert parent=='f5a1563391f93dace49cfedc97b6825364a07332'
    names=d.call(['git','diff-tree','--no-commit-id','--name-only','-r',head]).decode().splitlines()
    assert set(names)=={v['path']for v in supplied['remote_rows']}
    store={};rows=[]
    for v in supplied['remote_rows']:
        p=R/v['path'];raw=p.read_bytes();assert raw==v['content'].encode()
        oid=d.call(['git','rev-parse',head+':'+v['path']]).decode().strip();assert oid==v['oid']
        store[v['path']]=raw;rows.append(dict(path=v['path'],bytes=len(raw),sha256=d.sha(raw),actual_remote_git_blob_oid=oid,actual_remote_provider='GitHub_connector_fetch_blob'))
    git_count=len(rows);handoff=S/'LATEST_HANDOFF.md';history=handoff.read_bytes();history_stat=handoff.stat()
    name=str(handoff.relative_to(R));store[name]=history;rows.append(dict(path=name,bytes=len(history),sha256=d.sha(history),Release_only_complete_mutable_handoff_preimage=True))
    d.log(dict(actual_connector_Git_blob_bytes_verified=git_count,tag_actual_connector404=True))
    buf=io.BytesIO()
    with gzip.GzipFile(fileobj=buf,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as tar:
            for row in rows:
                m=tarfile.TarInfo(row['path']);m.size=row['bytes'];m.mode=0o644;m.mtime=0;tar.addfile(m,io.BytesIO(store[row['path']]))
    archive=buf.getvalue();d.check(archive,rows)
    index=dict(scope='V2231_IMPLEMENTATION_UNIT_AND_MUTABLE_STATUS_NOT_RUNTIME_QUALIFICATION',commit=head,parent=parent,files=rows,archive=dict(name='ALL_EXCEPTION_IMPLEMENTATION.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2231 all-exception capture implementation','-f','body=Bounded transient all-exception observer and quota-preheld writer source. CPU0 seven-family fault injection and actual unchanged WriteProxy-to-RAM routing tests only; quota/receipts explicit fixtures, no actual global reservation, original driver, filesystem encoder/fsync qualification, Source, model, plant, replay or audit. Formal48 unexecuted. Full mutable handoff preimage retained before current-status compaction. All member/index bytes verified. Late closure LOCAL.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create_V2231_release',timeout=30))
    assets=[]
    for n,raw,ctype in [('ALL_EXCEPTION_IMPLEMENTATION.tar.gz',archive,'application/gzip'),('ALL_EXCEPTION_IMPLEMENTATION.INDEX.json',rawindex,'application/json')]:
        a,remote=x.x.upload(release,n,raw,ctype)
        if n.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=n,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/row['path']).read_bytes())==row['sha256']for row in rows)
    status_not_frozen_input()
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    parts=history.decode().split('# AUTHORITATIVE ')
    retained=''.join('# AUTHORITATIVE '+v for v in parts[1:4])
    current=f'''# AUTHORITATIVE {time.strftime('%Y-%m-%d %H:%M:%S%z')}: V2231 implementation REMOTE CLOSED, physical NOT qualified\n\nCanonical V2231_STORAGE_BARRIER_CHECKPOINT.json. Git{head}/{git_count}actualremoteconnectorGitblobSHAs; Release{release['id']}/{len(rows)}members allactualremote block/member/whole/indexSHA. Unit fault matrix and WriteProxy RAM route passed; quota/receipts are UNIT fixtures. Production NPZ encoder/fsync/readback, actualquota, live driver/source/capacity and replay/auditor remain UNTESTED/UNQUALIFIED. No originalSource/model/physics/replay/audit, no owner, formal48unexecuted/12072closed7whole53valid12technical/20-new8unchanged/no mechanism gain. REVIEWexact/doublelocks idle after closure.\n\nComplete prior mutablehandoff history ({len(history)}B SHA256 {d.sha(history)}) is an actualverified member runs/v2152_weekend_research_program/LATEST_HANDOFF.md of {release['html_url']}, assetALL_EXCEPTION_IMPLEMENTATION.tar.gz/index. Current file retains newest3 preceding entries below. No scientificraw/input/anchor/source/once/barrier deleted, no globalcredit/baselinecap change. This late status/barrier is LOCAL, not recursively archived.\n\nNEXT Execute real source-bound quota-reserved writer filesystem lifecycle with all shapes/nonfinite/contacts/durability and error-tail cases; integrate unchanged scientific driver, complete all-in capacity and independent replay/auditor BEFORE newSource. Unit receipts grant no admission. MondayNov30 neworiginalstop07/finish09 unchanged.\n\n'''
    with handoff.open('w')as stream:stream.write(current+retained);stream.flush();os.fsync(stream.fileno())
    nowstat=handoff.stat();metadata_removed=history_stat.st_blocks*512-nowstat.st_blocks*512
    assert metadata_removed>0 and handoff.exists()
    d.put(d.PROOF,dict(passed=True,commit=head,parent=parent,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=git_count,release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,complete_old_mutable_handoff_member_path=name,complete_old_mutable_handoff_bytes=len(history),complete_old_mutable_handoff_sha256=d.sha(history),current_handoff_allocated_bytes_reduced=metadata_removed,current_handoff_kept_newest3_preceding_entries=True,current_handoff_excluded_actual56Source_and702inventory=True,no_scientific_raw_input_anchor_source_once_barrier_deleted=True,archive_and_index_RAM_only=True,new_global_credit=0,implementation_unit_checks_passed=True,actual_quota_and_callback_receipts_unit_fixtures_only=True,production_npz_encoder_fsync_readback_driver_source_capacity_replay_auditor_qualified=False,original_Source_model_NN_render_physics_replay_audit=0,original_jobs_running=False,physical_authorized=False,common120=dict(closed=72,whole=7,valid=53,technical=12,unexecuted=48),mechanism20_whole=8,new8_executed=0,mechanism_gain=False,REVIEW_exact=True,both_locks_held=True,late_closure_current_handoff_LOCAL=True,next='Real quota-bound filesystem writer lifecycle, live driver integration, complete source/dependency capacity and original independent replay-auditor before any physical owner',created_unix=time.time()))
    print(json.dumps(dict(passed=True,release_url=release['html_url'],metadata_allocated_reduced=metadata_removed,joint=used())))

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
