"""One source/unit/saved-record reporting closure, no model or input deletion."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time,urllib.error
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('V2255_reused_IO',R/'experiments/v2230_closed_synthetic_fixture_cleanup/deliver.py')
x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
H=S/'LATEST_HANDOFF.md';marker='V2255_BOOTSTRAP ';boots=[json.loads(v[len(marker):])for v in H.read_text().splitlines()if v.startswith(marker)];assert len(boots)==1;pre=boots[0]
RESULT=S/'COMBINED_PREFIX_RESERVATION.json'
d.J=S/'V2255_REMOTE_OPERATIONS.jsonl';d.PROOF=S/'V2255_STORAGE_BARRIER_CHECKPOINT.json'
d.START=time.monotonic()-(time.time()-pre['created_unix'])
TAG='phase-v2255-combined-prefix-reservation-20261129'
PARENT='0f477030e9fff68809cb887d41dd0f6cc6039930'

def used():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)],timeout=10).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
    assert used()+extra<=pre['joint_before']+pre['maximum_added_allocated']<2097152
    assert time.monotonic()-d.START<900
d.budget=budget;x.budget=budget;x.x.budget=budget
original_api=x.api
os.environ['GODEBUG']='http2client=0'
def log(value):
    if 'claim'in value:row={'c':value['claim'],'h':d.sha(json.dumps(value,sort_keys=True).encode())[:12]}
    elif 'returned'in value:row={'r':d.sha(json.dumps(value,sort_keys=True).encode())[:12],'rc':value['rc']}
    elif 'unknown'in value:row={'u':value['unknown'],'h':d.sha(json.dumps(value,sort_keys=True).encode())[:12]}
    else:return
    line='V2255_EVENT '+json.dumps(row,separators=(',',':'))+'\n';st=H.stat();budget()
    assert st.st_size+len(line.encode())<=st.st_blocks*512
    with H.open('a')as f:f.write(line);f.flush();os.fsync(f.fileno())
    assert H.stat().st_blocks==st.st_blocks
d.log=log

def api(args,**kw):
    if kw.get('mutation'):return original_api(args,**kw)
    budget()
    q=subprocess.run([str(d.GH),*args],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'))
    assert q.returncode==0 and len(q.stdout)<=2097152
    return q.stdout
d.gh=api

def status_not_frozen_input():
    name=str((S/'LATEST_HANDOFF.md').relative_to(R))
    eligibility=json.loads((S/'HISTORICAL_DUPLICATE_ELIGIBILITY_PRECHARGE.json').read_bytes())
    for path,h in eligibility['source_chain_SHA256'].items():
        raw=(R/path).read_bytes();assert d.sha(raw)==h and name not in raw.decode().replace('\\/','/')
    assert name.encode()not in gzip.decompress((R/'runs/v2181_combined_close_reservation/CLOSED_BAND_INVENTORY.json.gz').read_bytes())


def prepare():
    assert not d.J.exists()and not d.PROOF.exists();status_not_frozen_input()
    assert not d.call(['git','diff','--cached','--name-only']).strip()
    assert d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
    assert json.loads(RESULT.read_bytes())['checks_passed']
    names=sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]+[str(RESULT.relative_to(R))])
    d.call(['git','add','-f','--',*names],mutation='stage_V2255')
    d.call(['git','-c','gc.auto=0','commit','-m','Implement one combined prefix and complete closure reservation lifecycle'],mutation='commit_V2255')
    head=d.call(['git','rev-parse','HEAD']).decode().strip()
    d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='unique_push_V2255')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in names])))

def finish():
    assert not d.PROOF.exists();budget()
    events=[json.loads(v[len('V2255_EVENT '):])for v in H.read_text().splitlines()if v.startswith('V2255_EVENT ')]
    assert sum(v.get('c')=='unique_push_V2255'for v in events)==1
    assert not any('create'in str(v.get('c',''))for v in events)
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
    extra=set(result['source_SHA256'])|set(result['input_SHA256'])
    extra|={'experiments/v2254_normal_support_capture/normal_contract.py'}
    extra|={'experiments/v2251_cold_recording_adoption/driver_binding.py','experiments/v2252_original32_filter_assembly/driver_binding.py'}
    extra|={'experiments/v2248_planned_exception_filesystem/durable.py','experiments/v2247_planned_exception_channel/channel.py','experiments/v2235_guarded_driver_integration/driver_binding.py','experiments/v2235_guarded_driver_integration/recorder.py','experiments/v2235_guarded_driver_integration/contact_binding.py','experiments/v2235_guarded_driver_integration/contacts.py','experiments/v2231_all_exception_capture/observer.py','experiments/v2234_contact_writer_join/writer.py','experiments/v2232_reserved_writer_filesystem/cumulative_sink.py','experiments/v2231_all_exception_capture/reserved_sink.py','experiments/v2233_raw_contact_diagnostics/metadata_bits.py','experiments/v2249_active_exception_context/exception_context.py'}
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
    index=dict(scope='V2255_COMBINED_PREFIX_RESERVATION_NOT_LIVE_RENDERER_QUALIFICATION',commit=head,parent=PARENT,files=rows,archive=dict(name='COMBINED_PREFIX_RESERVATION.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2255 combined prefix reservation lifecycle','-f','body=Concrete one-hold lifecycle source using original quota hold rollback with explicit in-memory measured capacity fixture. Actual prefix plus prospective2200tail200errorstop,Nplus1 and arbitrary failed frame reserve before callback; returned callback changes logical state without modifying quota, preserving expired-grant reserved bytes. Exact2200 and200 SOFTWARE callbacks, quiescent segment continuation requires stopped proof and real quota; failure retains error reserve, unknown native poisons future calls and refuses fabricated Nplus1. Capture and Nplus1 share one spend before release; save fault retains hold/no retry. Callback serializers and driver are NOT integrated or physically qualified. No original Source/NLP/model/native/replay/scientific audit or formal48 execution. No codec/stop/window/TTL reset. Bootstrap/result uses4KiB net S2152 allowance, mutation claims in existing status allocation, full mutable preimage actually remote before reporting compaction enables canonical proof. Actual all block/member/whole/index SHA, RAM transport only, original inputs and anchors retained, no global credit. Late closure LOCAL.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create_V2255_release',timeout=30))
    assets=[]
    for name,raw,ctype in [('COMBINED_PREFIX_RESERVATION.tar.gz',archive,'application/gzip'),('COMBINED_PREFIX_RESERVATION.INDEX.json',rawindex,'application/json')]:
        a,remote=x.x.upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/v['path']).read_bytes())==v['sha256']for v in rows if v['path']!=history_name)
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    empty_removed=0
    for row in sorted(result['empty_fixture_directories'],key=lambda v:len(v['path']),reverse=True):
        p=R/row['path'];assert p.is_relative_to(S/'V2255_CONTROL_LAYOUT')and not p.is_symlink()and not list(p.iterdir())
        st=p.stat();assert(st.st_dev,st.st_ino)==(row['device'],row['inode']);p.rmdir();empty_removed+=st.st_blocks*512
    status_not_frozen_input()
    nowstat=handoff.stat();assert (nowstat.st_dev,nowstat.st_ino)==(history_stat.st_dev,history_stat.st_ino)and handoff.read_bytes().startswith(history)
    scope_events=[json.loads(v[len('V2255_EVENT '):])for v in handoff.read_text().splitlines()if v.startswith('V2255_EVENT ')]
    parts=history.decode().split('# AUTHORITATIVE ')
    retained=history.decode()[:1800]+'\n[Full exact previous mutable status retained at the actual remote restore pointer below.]\n'
    note='Full previous mutable status bytes '+str(len(history))+' SHA256 '+d.sha(history)+' are actually verified member '+history_name+' of '+release['html_url']+' asset COMBINED_PREFIX_RESERVATION.tar.gz/index. Older history remains linked recursively by its prior exact restore pointer. No scientific input/anchor/source/once/barrier deleted; no global credit. Late closure LOCAL.\n\n'
    with handoff.open('w')as stream:stream.write(retained+'\n'+note);stream.flush();os.fsync(stream.fileno())
    metadata_saved=history_stat.st_blocks*512-handoff.stat().st_blocks*512;assert metadata_saved>0
    final=dict(passed=True,commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],
        remote_git_blob_members=git_count,release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,
        archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,
        original_inputs_sources_anchors_retained=True,RAM_transport_only=True,new_global_credit=0,
        checks_passed=True,original_quota_hold_rollback_with_fixture_census=True,one_combined_prefix_closure_hold=True,
        SOFTWARE_segment_callbacks=2200,SOFTWARE_error_callbacks=200,expired_return_kept_hold=True,
        no_headroom_continuation_refused=True,unknown_native_and_serializer_retry_refused=True,
        capture_Nplus1_single_spend_implementation=True,serializer_driver_Source_capacity_audit_integrated=False,
        scope_mutation_claims_returns=scope_events,scope_bootstrap=pre,
        complete_mutable_handoff_preimage_SHA256=d.sha(history),complete_mutable_handoff_preimage_bytes=len(history),
        mutable_handoff_allocated_removed=metadata_saved,handoff_excluded56_source_and702_inventory=True,
        original_Source_NLP_models_native_replay_scientific_audit=0,original_jobs_running=False,
        common120=dict(closed=72,whole=7,valid=53,technical=12,unexecuted=48),mechanism20_whole=8,new8_executed=0,
        REVIEW_exact=True,both_locks_held=True,late_closure_current_handoff_LOCAL=True,created_unix=time.time(),
        next='Wire original capture.finish and Nplus1 into one actual quiescent combined spend without early release; connect explicit full stop phases, then actual FS/source/model/API/error bounds and original replay independent audit. This control matrix is not production permission.')
    assert len(json.dumps(final,separators=(',',':')).encode())<4096
    d.put(d.PROOF,final)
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
