"""One actual new IO scope retention/remote SHA/exact own-fixture cleanup."""
import fcntl,gzip,hashlib,importlib.util,io,json,os,stat,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent;FIX=R/'runs/v2260_quiescent_close_filesystem'
CP=S/'QUIESCENT_CLOSE_IO_CHECKPOINT.json';preimage=CP.read_bytes();pre=json.loads(preimage)['precharge']
spec=importlib.util.spec_from_file_location('V2260_existing_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(spec);spec.loader.exec_module(x);d=x.d
J=FIX/'LATE_TRANSPORT_LOCAL.jsonl';d.J=J
TAG='phase-v2260-quiescent-close-io-20261129';PARENT='844dbba893e092761f66ff319dc69054a4c22e42'
def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
    assert joint()<=pre['joint_before']+pre['maximum_added_allocated']<2097152
    assert int(subprocess.check_output(['du','-sx','-B1',str(FIX)]).split()[0])+extra<=pre['maximum_IO_fixture_allocated']
    assert time.time()-pre['created_unix']<900
    assert (J.stat().st_blocks*512 if J.exists()else 0)+((FIX/'RESULT.json').stat().st_blocks*512 if (FIX/'RESULT.json').exists()else 0)<pre['new_IO_root_metadata_upper']
d.budget=budget;x.budget=budget
original_gh=d.gh
os.environ['GODEBUG']='http2client=0'
def gh(args,**kw):
    if kw.get('mutation'):return original_gh(args,**kw)
    budget();q=subprocess.run([str(d.GH),*args],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'))
    assert q.returncode==0 and len(q.stdout)<=2097152
    return q.stdout
d.gh=gh

def identity(p):
    assert p.is_relative_to(FIX)and not p.is_symlink()and p.is_file();st=p.stat();raw=p.read_bytes()
    after=p.stat();assert(st.st_size,st.st_mtime_ns,st.st_dev,st.st_ino)==(after.st_size,after.st_mtime_ns,after.st_dev,after.st_ino)
    return dict(path=str(p.relative_to(R)),bytes=len(raw),allocated=st.st_blocks*512,sha256=d.sha(raw),mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino)
def selected():return sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md','.json'}]+[str(CP.relative_to(R)),str((FIX/'RESULT.json').relative_to(R))])
def prepare():
    assert json.loads(CP.read_bytes())['state']=='PRECHARGED_NOT_STARTED'and not J.exists()
    result=json.loads((FIX/'RESULT.json').read_bytes());assert result['child_reaped']
    assert not d.call(['git','diff','--cached','--name-only']).strip();assert d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
    names=selected();d.call(['git','add','-f','--',*names],mutation='stage58');d.call(['git','-c','gc.auto=0','commit','-m','Complete quiescent reserved close with one actual census and monotone byte debit'],mutation='commit58')
    head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push58')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in names])))
def finish():
    supplied=json.loads(sys.argv[2]);assert supplied['tag']==TAG and supplied['connector_actual404']is True
    assert sum(json.loads(v).get('claim')=='push58'for v in J.read_text().splitlines())==1
    head=d.call(['git','rev-parse','HEAD']).decode().strip();assert head==supplied['commit']and d.call(['git','rev-parse','HEAD^']).decode().strip()==PARENT
    assert set(selected())=={r['path']for r in supplied['remote_rows']}
    store={};rows=[]
    for row in supplied['remote_rows']:
        raw=(R/row['path']).read_bytes();assert raw==row['content'].encode()
        assert d.call(['git','rev-parse',head+':'+row['path']]).decode().strip()==row['oid']
        store[row['path']]=raw;rows.append(dict(path=row['path'],bytes=len(raw),sha256=d.sha(raw),actual_remote_git_blob_oid=row['oid']))
    git_count=len(rows);result=json.loads((FIX/'RESULT.json').read_bytes())
    owned=[identity(p)for p in sorted(FIX.rglob('*'))if p.is_file()and p!=J]
    for entry in owned:
        name=entry['path'];raw=(R/name).read_bytes()
        if name in store:
            next(r for r in rows if r['path']==name)['exact_cleanup_identity']=entry
        else:store[name]=raw;rows.append(dict(path=name,bytes=len(raw),sha256=d.sha(raw),exact_cleanup_identity=entry))
    extras=set(pre['input'])|{'experiments/v2257_coupled_capture_driver/capture_join.py','experiments/v2257_coupled_capture_driver/granted_quota.py','experiments/v2257_coupled_capture_driver/base_quota.py','experiments/v2255_combined_prefix_reservation/combined.py','experiments/v2254_normal_support_capture/normal_contract.py','experiments/v2252_original32_filter_assembly/capture.py','experiments/v858_nav2_verified/vehicle.py','experiments/v855_renewal_worker/instrumentation.py','experiments/v1436_pathlib_control_rename/bounded_io.py','experiments/v2242_current_census_binding/census.py','experiments/v2241_parent_readonly_transport/namespace.py'}
    for name in sorted(extras-set(store)):
        p=R/name;assert p.is_file()and not p.is_symlink();raw=p.read_bytes();store[name]=raw;rows.append(dict(path=name,bytes=len(raw),sha256=d.sha(raw),dependency_or_original_input=True))
    buf=io.BytesIO()
    with gzip.GzipFile(fileobj=buf,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as tar:
            for row in rows:
                m=tarfile.TarInfo(row['path']);m.size=row['bytes'];m.mode=0o644;m.mtime=0;tar.addfile(m,io.BytesIO(store[row['path']]))
    archive=buf.getvalue();d.check(archive,rows)
    index=dict(scope='V2260_QUIESCENT_CLOSE_IO_STATIC_FIXTURE_NOT_PHYSICS',commit=head,parent=PARENT,files=rows,archive=dict(name='QUIESCENT_CLOSE_IO.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))],exact_cleanup_manifest=owned)
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2260 quiescent protected close filesystem IO','-f','body=New substantive quiescent close byte-admission revision after CLOSED V2258 timeout, not an old test restart or codec/layout change. ONE actual immutable census under existing held reservations before output; sealed single writer readonly namespace exact canonical targets, conservative uncompressed serializer caps and monotone cumulative perfile block debit for every create/header/overwrite byte. No compression/free-space credit or normal grant/TTL/window reset. Same four original serializer static profiles,2400 fullstate69contact frames, initial-only, available68900NaNcontactgap and injectedNplus1-before-create fault. Actual original quota OutputBoundary Vehicle.finish dump NPZ/gzip and independent stdlib NPY bit readback/fsync; counters instrument protected actual census count and writes. Original old360s timeout remains failed; new shorter180s worker window. Actual result and timing in RESULT; no assumed physical PASS. Source/NLP/model/native/replay/scientific audit0/formal48unexecuted. Fresh702and5linktexts61proof before new root, exact remote allSHA then ownfixturecleanup, lateLOCALjournal retained/no global credit. Precharge historic descriptor flags refer to V2258 and are not new repeated probes. Full productionSource/dependency/model/API/error/replayauditor still required.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create58',timeout=30))
    assets=[]
    for name,raw,ctype in [('QUIESCENT_CLOSE_IO.tar.gz',archive,'application/gzip'),('QUIESCENT_CLOSE_IO.INDEX.json',rawindex,'application/json')]:
        a,remote=x.upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/r['path']).read_bytes())==r['sha256']for r in rows)
    d.log(dict(claim='exact_owned_fixture_cleanup58',manifest_sha256=d.sha(json.dumps(owned,sort_keys=True,separators=(',',':')).encode()),files=len(owned)))
    removed=0
    for row in owned:
        p=R/row['path'];assert identity(p)==row;p.unlink();removed+=row['allocated']
    for p in sorted([p for p in FIX.rglob('*')if p.is_dir()],key=lambda p:len(p.parts),reverse=True):
        assert not p.is_symlink()and not list(p.iterdir());st=p.stat();p.rmdir();removed+=st.st_blocks*512
    assert sorted(p.name for p in FIX.iterdir())==[J.name]
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    assert CP.read_bytes()==preimage
    profiles=[[p['label'],p['fixture_rows'],p['canonical_complete'],p['fault']is not None,bool(p['release_order'])]for p in result.get('profiles',[])]
    final=dict(state='CLOSED_IO_ONLY',passed=True,filesystem_checks_passed=result['filesystem_checks_passed'],first_error=(result.get('first_error')or('OWNED_IO_CHILD_RC_'+str(result['returncode'])))if not result['filesystem_checks_passed']else None,child_returncode=result['returncode'],precharge=pre,commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=git_count,release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,exact_cleanup_manifest_in_actual_remote_index=True,own_fixture_files_deleted=len(owned),owned_fixture_allocated_removed=removed,late_LOCAL_journal_retained=str(J.relative_to(R)),late_LOCAL_journal_sha256=d.sha(J.read_bytes()),fresh702=result['fresh_inventory']['rows'],fresh_linktexts=result['fresh_inventory']['linktexts'],fresh_proof_SHA_count=result['fresh_inventory']['proof_SHA_count']+result['fresh_inventory']['closed_math_proof_SHA_count'],child_reaped=True,wall_s=result['wall_s'],profiles=profiles,protected_census_calls=[p['protected_census_calls']for p in result.get('profiles',[])],protected_write_interceptions=[p['close_debit']['write_interceptions']for p in result.get('profiles',[])],descriptor_flags_inherited_from_closed_V2258=True,original_Source_NLP_model_native_replay_scientific_audit=0,physical_authorized=False,formal48_executed=0,new_global_credit=0,all_anchors_inputs_sources_retained=True,REVIEW_exact=True,both_locks_held=True,late_checkpoint_LOCAL=True,created_unix=time.time())
    raw=json.dumps(final,separators=(',',':')).encode()+b'\n';assert len(raw)<=4096
    with CP.open('wb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    budget();print(json.dumps(dict(passed=True,filesystem_checks_passed=result['filesystem_checks_passed'],release_url=release['html_url'],removed=removed,joint=joint())))
if __name__=='__main__':
    files=[]
    try:
        assert os.sched_getaffinity(0)=={5}
        for name in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/name).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);files.append(f)
        {'prepare':prepare,'finish':finish}[sys.argv[1]]()
    except BaseException as error:
        if FIX.exists() and(FIX/'RESULT.json').exists():d.log(dict(error=repr(error),no_blind_retry=True))
        print(json.dumps(dict(passed=False,error=repr(error))));raise SystemExit(1)
    finally:
        for f in files:f.close()
