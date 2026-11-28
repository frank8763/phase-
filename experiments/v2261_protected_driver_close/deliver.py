"""Single new source closure; actual remote bytes, no disk transport or raw deletion."""
import base64,fcntl,gzip,hashlib,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';CP=S/'PROTECTED_DRIVER_CLOSE_CHECKPOINT.json'
spec=importlib.util.spec_from_file_location('V2261_RAM_transport',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(spec);spec.loader.exec_module(x);d=x.d
pre=json.loads(CP.read_bytes())['precharge'];TAG='phase-v2261-protected-driver-close-20261129';PARENT='82fa7a648589cbb64bf5ae0db5adc42bfeb49db1'
def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
    assert joint()+extra<=pre['joint_before']+pre['maximum_added_allocated']<2097152
    assert time.time()-pre['created_unix']<900
    assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=pre['preparation_source_upper']
def put(value):
    raw=json.dumps(value,separators=(',',':')).encode()+b'\n';assert len(raw)<=4096
    with CP.open('wb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
def log(value):
    if not any(k in value for k in ['claim','unknown','error']):return
    v=json.loads(CP.read_bytes());v['events'].append({k:val for k,val in value.items()if k in {'claim','unknown','error'}});put(v)
d.log=log;d.budget=budget;x.budget=budget
original=d.gh
os.environ['GODEBUG']='http2client=0'
def gh(args,**kw):
    if kw.get('mutation'):return original(args,**kw)
    budget();q=subprocess.run([str(d.GH),*args],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'))
    assert q.returncode==0 and len(q.stdout)<=2097152
    return q.stdout
d.gh=gh
NAMES=['PROTOCOL.md','driver.py','context.py','driver_binding.py','capture_join.py','close_debit.py','inspect_join.py','deliver.py']
def selected():return sorted([str((C/n).relative_to(R))for n in NAMES]+[str(CP.relative_to(R))])
def prepare():
    v=json.loads(CP.read_bytes());assert v['state']=='SOURCE_CONTROL_CHECKED_NOT_QUALIFIED'and not v['events']
    assert not d.call(['git','diff','--cached','--name-only']).strip()and d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
    d.call(['git','add','-f','--',*selected()],mutation='stage_V2261')
    d.call(['git','-c','gc.auto=0','commit','-m','Integrate one-use protected close into dormant original32 driver'],mutation='commit_V2261')
    head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push_V2261')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in selected()])))
def finish():
    supplied=json.loads(sys.argv[2]);assert supplied['connector_actual404']is True and supplied['tag']==TAG
    v=json.loads(CP.read_bytes());assert sum(e.get('claim')=='push_V2261'for e in v['events'])==1
    head=d.call(['git','rev-parse','HEAD']).decode().strip();assert supplied['commit']==head and d.call(['git','rev-parse','HEAD^']).decode().strip()==PARENT
    assert set(selected())=={r['path']for r in supplied['remote_rows']}
    rows=[];store={}
    for row in supplied['remote_rows']:
        raw=d.call(['git','show',head+':'+row['path']]);assert raw==row['content'].encode()
        assert row['oid']==d.call(['git','rev-parse',head+':'+row['path']]).decode().strip()
        if row['path']!=str(CP.relative_to(R)):assert raw==(R/row['path']).read_bytes()
        store[row['path']]=raw;rows.append(dict(path=row['path'],bytes=len(raw),sha256=d.sha(raw),actual_remote_git_blob_oid=row['oid']))
    git_count=len(rows)
    extras={str(p.relative_to(R))for p in C.glob('*.py')}
    extras|={str((R/'experiments/v2257_coupled_capture_driver'/n).relative_to(R))for n in ['driver.py','context.py','driver_binding.py']}
    extras|={'experiments/v2260_quiescent_close_filesystem/capture_join.py','experiments/v2260_quiescent_close_filesystem/close_debit.py','experiments/v2255_combined_prefix_reservation/combined.py','experiments/v2254_normal_support_capture/normal_contract.py','experiments/v2254_normal_support_capture/driver_binding.py','experiments/v2252_original32_filter_assembly/capture.py','runs/v2152_weekend_research_program/QUIESCENT_CLOSE_IO_CHECKPOINT.json','runs/v2152_weekend_research_program/LATEST_HANDOFF.md'}
    for name in sorted(extras-set(store)):
        p=R/name;assert p.is_file()and not p.is_symlink();raw=p.read_bytes();store[name]=raw;rows.append(dict(path=name,bytes=len(raw),sha256=d.sha(raw),Release_only_dependency_or_status=True))
    b=io.BytesIO()
    with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as tar:
            for r in rows:
                n=tarfile.TarInfo(r['path']);n.size=r['bytes'];n.mode=0o644;n.mtime=0;tar.addfile(n,io.BytesIO(store[r['path']]))
    archive=b.getvalue();d.check(archive,rows)
    index=dict(scope='V2261_DORMANT_SOURCE_CONTROL_NOT_PHYSICAL',commit=head,files=rows,archive=dict(name='PROTECTED_DRIVER_CLOSE.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2261 one-use protected driver close source','-f','body=Actual dormant original32 driver source now composes V2260 protected close around both canonical and available-prefix original serializers, with immutable original-window close deadline, one-use entry and owner/boot/grant/seal/hold/spending revalidation before the real snapshot. Entire corrected finish AST exact after erasing wrapper; driver AST exact except namespace/deadline. Stdlib dummy control lifecycle probes only: no original source/model/native/IO/replay/scientific audit/formal48 execution. Prior V2260 actual IO remains closed and is not rerun; physical authority DENY retained. All source/control/precharge retained; every actual remote Gitblob and Release block/member/whole/index SHA readback, RAM transport no disk cache and no raw deletion/credit. Terminal checkpoint/status later LOCAL; full actual source/model/error/initializer/replay-auditor qualification remains pending.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create_V2261',timeout=30))
    assets=[]
    for name,raw,ctype in [('PROTECTED_DRIVER_CLOSE.tar.gz',archive,'application/gzip'),('PROTECTED_DRIVER_CLOSE.INDEX.json',rawindex,'application/json')]:
        a,remote=x.upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all((R/r['path']).read_bytes()==store[r['path']]for r in rows if r['path']!=str(CP.relative_to(R)))
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    final=dict(state='CLOSED_SOURCE_CONTROL_ONLY',passed=True,precharge=pre,result=v['result'],events=json.loads(CP.read_bytes())['events'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=git_count,release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_sha256=d.sha(archive),archive_bytes=len(archive),index_sha256=d.sha(rawindex),assets=assets,original_source_model_native_IO_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,physical_authorized=False,REVIEW_exact=True,both_locks_held=True,all_inputs_anchors_retained=True,cleanup_bytes=0,new_global_credit=0,RAM_transport_only=True,late_terminal_LOCAL=True,created_unix=time.time(),next='Complete genuine dynamic runtime source closure/configs/model API/error/initializer and original replay independent auditor before actual scientific Source')
    put(final);budget();print(json.dumps(dict(passed=True,commit=head,release_id=release['id'],members=len(rows),joint=joint())))
if __name__=='__main__':
    handles=[]
    try:
        assert os.sched_getaffinity(0)=={5}
        for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);handles.append(f)
        {'prepare':prepare,'finish':finish}[sys.argv[1]]()
    except BaseException as error:
        log(dict(error=repr(error)));print(json.dumps(dict(passed=False,error=repr(error))));raise SystemExit(1)
    finally:
        for f in handles:f.close()
