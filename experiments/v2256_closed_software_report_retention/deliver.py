"""Zero-additional-allocation bootstrap, exact backed-up closed report cleanup."""
import fcntl,gzip,hashlib,importlib.util,io,json,os,stat,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('V2256_RAM_transport',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
H=S/'LATEST_HANDOFF.md';rawpre=(C/'CANDIDATES.json').read_bytes();assert 'V2256_BOOTSTRAP '+hashlib.sha256(rawpre).hexdigest() in H.read_text();PRE=json.loads(rawpre);PARENT='3bd295f669d4594be79a15a83ca954953c651817';TAG='phase-v2256-closed-software-reports-cleanup-20261129';PROOF=S/'V2256_STORAGE_BARRIER_CHECKPOINT.json';cleaned=False
def used():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)],timeout=10).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
    bound=PRE['joint_before'] if not cleaned else PRE['joint_before']-sum(r['allocated']for r in PRE['candidates'])+PRE['maximum_added_after_cleanup']
    assert used()+extra<=bound<2097152 and time.time()-PRE['created_unix']<900
def log(value):
    if 'claim'not in value and 'unknown'not in value:return
    label=value.get('claim',value.get('unknown'))
    line='V2256c '+label+' '+d.sha(json.dumps(value,sort_keys=True).encode())[:8]+'\n'
    st=H.stat();budget();assert st.st_size+len(line.encode())<=st.st_blocks*512
    with H.open('a')as f:f.write(line);f.flush();os.fsync(f.fileno())

d.budget=budget;d.log=log;x.budget=budget
original_gh=d.gh
os.environ['GODEBUG']='http2client=0'
def gh(args,**kw):
    if kw.get('mutation'):return original_gh(args,**kw)
    budget();q=subprocess.run([str(d.GH),*args],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'))
    assert q.returncode==0 and len(q.stdout)<=2097152
    return q.stdout
d.gh=gh

def identity(path):
    assert path.parent==S and not path.is_symlink();st=path.lstat();assert stat.S_ISREG(st.st_mode)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        with os.fdopen(os.dup(fd),'rb')as f:raw=f.read()
        end=os.fstat(fd);assert(st.st_size,st.st_mtime_ns,st.st_dev,st.st_ino)==(end.st_size,end.st_mtime_ns,end.st_dev,end.st_ino)
    finally:os.close(fd)
    return dict(path=str(path.relative_to(R)),bytes=st.st_size,allocated=st.st_blocks*512,sha256=d.sha(raw),mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino,nlink=st.st_nlink)
def eligibility():
    plan=json.loads((S/'HISTORICAL_DUPLICATE_ELIGIBILITY_PRECHARGE.json').read_bytes())
    inv=gzip.decompress((R/'runs/v2181_combined_close_reservation/CLOSED_BAND_INVENTORY.json.gz').read_bytes())
    allowed={
        'COLD_RECORDING_ADOPTION':{'experiments/v2251_cold_recording_adoption/check_binding.py','experiments/v2251_cold_recording_adoption/deliver.py'},
        'FORMAL32_ASSEMBLY':{'experiments/v2252_original32_filter_assembly/FIRST_inspect_assembly.py','experiments/v2252_original32_filter_assembly/inspect_assembly.py','experiments/v2252_original32_filter_assembly/deliver.py'},
        'NORMAL_SUPPORT_CAPTURE':{'experiments/v2254_normal_support_capture/readout.py','experiments/v2254_normal_support_capture/deliver.py'},
        'COMBINED_PREFIX_RESERVATION':{'experiments/v2255_combined_prefix_reservation/check_lifecycle.py','experiments/v2255_combined_prefix_reservation/deliver.py'}}
    for candidate in PRE['candidates']:
        name=candidate['path'];p=R/name;assert identity(p)==candidate
        for path,h in plan['source_chain_SHA256'].items():
            raw=(R/path).read_bytes();assert d.sha(raw)==h and name not in raw.decode().replace('\\/','/')
        assert name.encode()not in inv
        for path in ['runs/v2181_combined_close_reservation/CLOSED_BAND_CREDIT.json','runs/v2152_weekend_research_program/CLOSED_V2184_PREPARATION_BAND.json','experiments/v2242_current_census_binding/census.py']:
            assert name.encode()not in(R/path).read_bytes()
        report=json.loads(p.read_bytes());assert report['checks_passed'] and report.get('formal48_executed',0)==0
        query=subprocess.run(['rg','-l',p.stem,'experiments'],cwd=R,capture_output=True,timeout=20);assert query.returncode==0
        readers=set(query.stdout.decode().splitlines())-{str(Path(__file__).relative_to(R)),str((C/'PROTOCOL.md').relative_to(R)),str((C/'CANDIDATES.json').relative_to(R))}
        assert readers==allowed[p.stem],(p.stem,readers)
    return [R/r['path']for r in PRE['candidates']]

def selected():return sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in('.py','.md','.json')]+[r['path']for r in PRE['candidates']])
def prepare():
    assert not PROOF.exists();eligibility();assert not d.call(['git','diff','--cached','--name-only']).strip()
    assert d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
    d.call(['git','add','-f','--',*selected()],mutation='stage56');d.call(['git','-c','gc.auto=0','commit','-m','Retain four closed software inspection reports before exact duplicate cleanup'],mutation='commit56')
    head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push56')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in selected()])))
def finish():
    global cleaned
    assert not PROOF.exists();budget();candidate=eligibility();supplied=json.loads(sys.argv[2]);assert supplied['tag']==TAG and supplied['connector_actual404']is True
    assert sum(v.startswith('V2256c push56 ')for v in H.read_text().splitlines())==1
    head=d.call(['git','rev-parse','HEAD']).decode().strip();assert head==supplied['commit']and d.call(['git','rev-parse','HEAD^']).decode().strip()==PARENT
    assert set(selected())=={r['path']for r in supplied['remote_rows']};store={};rows=[]
    for r in supplied['remote_rows']:
        raw=(R/r['path']).read_bytes();assert raw==r['content'].encode()and d.call(['git','rev-parse',head+':'+r['path']]).decode().strip()==r['oid']
        store[r['path']]=raw;rows.append(dict(path=r['path'],bytes=len(raw),sha256=d.sha(raw),actual_remote_git_blob_oid=r['oid']))
    buf=io.BytesIO()
    with gzip.GzipFile(fileobj=buf,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as t:
            for r in rows:
                m=tarfile.TarInfo(r['path']);m.size=r['bytes'];m.mode=0o644;m.mtime=0;t.addfile(m,io.BytesIO(store[r['path']]))
    archive=buf.getvalue();d.check(archive,rows)
    index=dict(scope='CLOSED_C2192_PATH_CENSUS_RETAINED_NO_INVENTORY_RERUN',commit=head,parent=PARENT,files=rows,archive=dict(name='CLOSED_SOFTWARE_REPORTS.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))],exact_cleanup_candidates=PRE['candidates'])
    ri=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(ri)+len(archive)<=2097152
    release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2256 closed software report retention','-f','body=Retain four closed software inspection/control report copies: cold recorder adoption, original32 assembly, normal-support source readout and combined reservation matrix. Actual every Gitblob and Release block/member/whole/index SHA, then exact SHA-size-mtime-device-inode unlink those report copies only. Canonical barriers, source, original physical observations, current source dependencies, once/owner records and scientific anchors remain local. Actual reader scan finds only their CLOSED producers; no tests/qualifications rerun. Complete reports remain restorable from Git or this new independent Release. Zero growth bootstrap in existing mutable status, RAM transports, no global credit or quota reset. Formal48 still unexecuted, no model/Source/NLP/native/replay/scientific audit. Space is reporting allowance for actual serializer integration, not physical permission. Late closure LOCAL.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create56',timeout=30))
    assets=[]
    for name,raw,kind in [('CLOSED_SOFTWARE_REPORTS.tar.gz',archive,'application/gzip'),('CLOSED_SOFTWARE_REPORTS.INDEX.json',ri,'application/json')]:
        a,remote=x.upload(release,name,raw,kind)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/r['path']).read_bytes())==r['sha256']for r in rows);eligibility()
    log(dict(claim='unlink56',exact_identities=PRE['candidates'],all_actual_remote_SHA=True,release_id=release['id']))
    for row in PRE['candidates']:
        p=R/row['path'];assert identity(p)==row;p.unlink()
    cleaned=True;assert all(not(R/r['path']).exists()for r in PRE['candidates']);budget()
    d.put(PROOF,dict(passed=True,commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(rows),release_members=len(rows),archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(ri),assets=assets,actual_remote_block_member_whole_index_SHA=True,exact_cleanup_identities=PRE['candidates'],reporting_duplicate_allocated_removed=sum(r['allocated']for r in PRE['candidates']),new_global_credit=0,baseline_unchanged=14873092096,all_caps_unchanged=True,closed_software_control_or_inspection_not_reexecuted_or_requalified=True,current_source56_inventory702_inputs_and_anchors_retained=True,RAM_transport_only=True,bootstrap_precharge=PRE,original_Source_NLP_model_native_replay_scientific_audit_calls=0,formal_remaining=48,common120=dict(closed=72,whole=7,valid=53,technical=12,unexecuted=48),mechanism_gain=False,original_jobs_running=False,REVIEW_exact=True,both_locks_held=True,late_closure_LOCAL=True,created_unix=time.time()))
    print(json.dumps(dict(passed=True,release_url=release['html_url'],joint=used(),removed_reporting_allocated=sum(r['allocated']for r in PRE['candidates']),new_global_credit=0)))
if __name__=='__main__':
    handles=[]
    try:
        assert os.sched_getaffinity(0)=={5}
        for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);handles.append(f)
        assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
        {'prepare':prepare,'finish':finish}[sys.argv[1]]()
    except BaseException as e:
        print(json.dumps(dict(passed=False,error=repr(e),no_blind_retry=True)));raise SystemExit(1)
    finally:
        for f in handles:f.close()
