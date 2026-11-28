"""One source/unit/saved-record reporting closure, no model or input deletion."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time,urllib.error
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('V2252_reused_IO',R/'experiments/v2230_closed_synthetic_fixture_cleanup/deliver.py')
x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
PRE=S/'FORMAL32_ASSEMBLY_PRECHARGE.json';pre=json.loads(PRE.read_bytes())
RESULT=S/'FORMAL32_ASSEMBLY.json'
d.J=S/'V2252_REMOTE_OPERATIONS.jsonl';d.PROOF=S/'V2252_STORAGE_BARRIER_CHECKPOINT.json'
d.START=time.monotonic()-(time.time()-pre['created_unix'])
TAG='phase-v2252-original32-filter-assembly-20261129'
PARENT='e70f62349aebe74f2a6aa23e62a1a5ff2386b524'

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
    assert not d.J.exists()and not d.PROOF.exists();status_not_frozen_input()
    assert not d.call(['git','diff','--cached','--name-only']).strip()
    assert d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
    assert json.loads(RESULT.read_bytes())['checks_passed']
    names=sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md','.json'}]+[str(PRE.relative_to(R)),str(RESULT.relative_to(R))])
    d.call(['git','add','-f','--',*names],mutation='stage_V2252')
    d.call(['git','-c','gc.auto=0','commit','-m','Assemble original32 matched filter modules with faithful conditioned PCBF and shared route supervisor'],mutation='commit_V2252')
    head=d.call(['git','rev-parse','HEAD']).decode().strip()
    d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='unique_push_V2252')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in names])))

def finish():
    assert not d.PROOF.exists();budget()
    events=[json.loads(v)for v in d.J.read_text().splitlines()]
    assert sum(v.get('claim')=='unique_push_V2252'for v in events)==1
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
    extra=set(result['source_SHA256'])|set(result['input_SHA256'])
    assembly=json.loads((C/'ASSEMBLY.json').read_bytes())
    extra|={v['source'] for v in assembly['rows']}
    extra|={'experiments/v2251_cold_recording_adoption/driver_binding.py','experiments/v2242_current_census_binding/census.py'}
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
    index=dict(scope='V2252_FORMAL32_ASSEMBLY_NOT_LIVE_RENDERER_QUALIFICATION',commit=head,parent=PARENT,files=rows,archive=dict(name='FORMAL32_ASSEMBLY.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2252 original32 matched filter source assembly','-f','body=Fresh actual local module assembly for original32 PSF and conditioned PCBF. Common public route frontend, same nominal/action mapping/5-native cadence/full2200stop supervisor. PSF reachable numerical branch AST exact; PCBF V2162 minimal initial slack plus conditioning selected explicitly, whose historical physical runtime was never admitted. Real context namespaces and metadata reader resolve for both methods; 48 literal C-relative module edges exist, actual stdlib compile/import only. First inspection failure preserved: unused historical generic SVG2210 audit referenced missing origin; retain exact generic_ast and omit only dead fixed2210 audit entry, one prefrozen correction in same scope. Implement initial F64 shape/dtype/perfield8192byte guard, exact PCBF eligibility in auditor and common60000total reserve. Actual physics/NLP/Source/replay/scientific audit0, original48 remain unexecuted, driver and both authority paths remain denied pending full dependencies/capacity/errorbound/replay-auditor qualification. Complete mutable handoff preimage retained and actually SHA verified before reporting compaction; no input anchor cleanup or global credit. Late closure LOCAL.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create_V2252_release',timeout=30))
    assets=[]
    for name,raw,ctype in [('FORMAL32_ASSEMBLY.tar.gz',archive,'application/gzip'),('FORMAL32_ASSEMBLY.INDEX.json',rawindex,'application/json')]:
        a,remote=x.x.upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/v['path']).read_bytes())==v['sha256']for v in rows)
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    empty_removed=0
    for row in sorted(result['empty_fixture_directories'],key=lambda v:len(v['path']),reverse=True):
        p=R/row['path'];assert p.is_relative_to(S/'V2252_CONTROL_LAYOUT')and not p.is_symlink()and not list(p.iterdir())
        st=p.stat();assert(st.st_dev,st.st_ino)==(row['device'],row['inode']);p.rmdir();empty_removed+=st.st_blocks*512
    status_not_frozen_input()
    nowstat=handoff.stat();assert (nowstat.st_size,nowstat.st_mtime_ns,nowstat.st_dev,nowstat.st_ino)==(history_stat.st_size,history_stat.st_mtime_ns,history_stat.st_dev,history_stat.st_ino)and handoff.read_bytes()==history
    parts=history.decode().split('# AUTHORITATIVE ')
    retained=''.join('# AUTHORITATIVE '+v for v in parts[1:2])
    note='Full previous mutable status bytes '+str(len(history))+' SHA256 '+d.sha(history)+' are actually verified member '+history_name+' of '+release['html_url']+' asset FORMAL32_ASSEMBLY.tar.gz/index. Older history remains linked recursively by its prior exact restore pointer. No scientific input/anchor/source/once/barrier deleted; no global credit. Late closure LOCAL.\n\n'
    with handoff.open('w')as stream:stream.write(retained+'\n'+note);stream.flush();os.fsync(stream.fileno())
    metadata_saved=history_stat.st_blocks*512-handoff.stat().st_blocks*512;assert metadata_saved>0
    d.put(d.PROOF,dict(passed=True,commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=git_count,release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,original_inputs_sources_anchors_retained=True,eligible_transport_cleanup=0,RAM_archive_index_only=True,new_global_credit=0,original_baseline_unchanged=14873092096,V2226_unique_credit_not_recounted=True,checks_passed=True,materialized_local_modules=result['actual_compiled_local_modules'],C_relative_module_edges=result['actual_C_relative_module_edges'],stdlib_context_imports_two_methods=True,first_inspection_failure_retained=True,PSF_branch_AST_exact=True,PCBF_conditioned_V2162_selected=True,common_original32_frontend_implemented=True,initial_F64_shape_dtype_field_limit_implemented=True,empty_control_fixture_allocated_removed=empty_removed,complete_mutable_handoff_preimage_SHA256=d.sha(history),complete_mutable_handoff_preimage_bytes=len(history),mutable_handoff_allocated_removed=metadata_saved,handoff_excluded56_source_and702_inventory=True,no_mujoco_import_or_native_model_load=True,internal_exception_string_bounds_qualified=False,complete_contact_capacity_proven=False,live_context_dependencies_fullcapacity_Source_independent_replay_auditor_qualified=False,original_Source_vehicle_factory_model_NN_renderer_physics_replay_scientific_audit_calls=0,original_jobs_running=False,physical_authorized=False,common120=dict(closed=72,whole=7,valid=53,technical=12,unexecuted=48),mechanism20_whole=8,new8_executed=0,mechanism_gain=False,REVIEW_exact=True,both_locks_held=True,late_closure_current_handoff_LOCAL=True,next='Complete full original32 normal and failure capacity, internal error bound, dynamic external dependency closure and actual source qualification/replay-auditor integration. New matched PSF-PCBF local source now exists; SCCR/PRIEST still need method assembly. Do not rerun closed tests or claim48formal executed. No campaign shutdown.',created_unix=time.time()))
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
