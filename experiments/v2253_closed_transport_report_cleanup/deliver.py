"""Zero-additional-allocation bootstrap, exact backed-up closed report cleanup."""
import fcntl,gzip,importlib.util,io,json,os,stat,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('V2253_RAM_transport',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
H=S/'LATEST_HANDOFF.md';marker='V2253_BOOTSTRAP ';values=[json.loads(v[len(marker):])for v in H.read_text().splitlines()if v.startswith(marker)];assert len(values)==1
PRE=values[0];PARENT='1ce9625b61de53be3328069c62d1654f72333cff';TAG='phase-v2253-closed-transport-report-cleanup-20261129';PROOF=S/'V2253_STORAGE_BARRIER_CHECKPOINT.json';cleaned=False
def used():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)],timeout=10).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
    bound=PRE['joint_before'] if not cleaned else PRE['joint_before']-PRE['candidate']['allocated']+PRE['maximum_added_after_cleanup']
    assert used()+extra<=bound<2097152 and time.time()-PRE['created_unix']<900
def log(value):
    if not any(k in value for k in ('claim','returned','unknown')):return
    key=next((k for k in('claim','returned','unknown')if k in value),'evidence')
    label=str(value.get(key,'verify'));v=dict(V2253=key+':'+label,h=d.sha(json.dumps(value,sort_keys=True,separators=(',',':')).encode())[:16])
    if 'rc'in value:v['rc']=value['rc']
    line=json.dumps(v,separators=(',',':'))+'\n';st=H.stat();assert st.st_size+len(line.encode())<=st.st_blocks*512
    budget()
    with H.open('a')as f:f.write(line);f.flush();os.fsync(f.fileno())
    assert H.stat().st_blocks==st.st_blocks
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
    name=PRE['candidate']['path'];p=R/name;assert identity(p)==PRE['candidate']
    plan=json.loads((S/'HISTORICAL_DUPLICATE_ELIGIBILITY_PRECHARGE.json').read_bytes())
    for path,h in plan['source_chain_SHA256'].items():
        raw=(R/path).read_bytes();assert d.sha(raw)==h and name not in raw.decode().replace('\\/','/')
    inv=gzip.decompress((R/'runs/v2181_combined_close_reservation/CLOSED_BAND_INVENTORY.json.gz').read_bytes());assert name.encode()not in inv
    for path in ['runs/v2181_combined_close_reservation/CLOSED_BAND_CREDIT.json','runs/v2152_weekend_research_program/CLOSED_V2184_PREPARATION_BAND.json','experiments/v2242_current_census_binding/census.py']:
        assert name.encode()not in(R/path).read_bytes()
    diagnostic=json.loads(p.read_bytes());assert diagnostic['complete_actual_remote_block_member_whole_index_proof_verified_here'] is False
    assert diagnostic['scope']=='DISJOINT54_REMAINING_LARGE_ARCHIVES_EXISTING_METADATA_ONLY'
    result=subprocess.run(['rg','-l','REMAINING_TRANSPORT_METADATA','experiments'],cwd=R,capture_output=True,timeout=20);assert result.returncode==0
    readers=set(result.stdout.decode().splitlines())-{str(Path(__file__).relative_to(R)),str((C/'PROTOCOL.md').relative_to(R))}
    assert readers=={'experiments/v2192_remaining_transport_metadata/census.py'},readers
    return p
def selected():return sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in('.py','.md')]+[PRE['candidate']['path']])
def prepare():
    assert not PROOF.exists();eligibility();assert not d.call(['git','diff','--cached','--name-only']).strip()
    assert d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
    d.call(['git','add','-f','--',*selected()],mutation='stage53');d.call(['git','-c','gc.auto=0','commit','-m','Retain closed transport eligibility diagnostic remotely before exact reporting duplicate cleanup'],mutation='commit53')
    head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push53')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in selected()])))
def finish():
    global cleaned
    assert not PROOF.exists();budget();candidate=eligibility();supplied=json.loads(sys.argv[2]);assert supplied['tag']==TAG and supplied['connector_actual404']is True
    assert sum('"V2253":"claim:push53"'in v for v in H.read_text().splitlines())==1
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
    index=dict(scope='CLOSED_C2192_PATH_CENSUS_RETAINED_NO_INVENTORY_RERUN',commit=head,parent=PARENT,files=rows,archive=dict(name='CLOSED_TRANSPORT_REPORT.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))],exact_cleanup_candidate=PRE['candidate'])
    ri=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(ri)+len(archive)<=2097152
    release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2253 closed transport eligibility diagnostic retention','-f','body=Retain one closed unqualified C2192 transport diagnostic in Git and this independent Release, then remove only the exact verified local reporting duplicate. No library files, scientific trajectory, current input, source, once, closure or anchor deletion. Old C2192 never rerun or requalified; C2203 remains closed. Zero-additional-allocation bootstrap claims in existing mutable handoff until exact cleanup, archives/index RAM only. All block/member/whole/index SHA actual readback before unlink. No global credit or quota change. 48formal still unexecuted; no Source/model/native/replay/scientific audit. Late closure LOCAL.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create53',timeout=30))
    assets=[]
    for name,raw,kind in [('CLOSED_TRANSPORT_REPORT.tar.gz',archive,'application/gzip'),('CLOSED_TRANSPORT_REPORT.INDEX.json',ri,'application/json')]:
        a,remote=x.upload(release,name,raw,kind)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/r['path']).read_bytes())==r['sha256']for r in rows);eligibility();assert identity(candidate)==PRE['candidate']
    log(dict(claim='unlink53',exact_identity=PRE['candidate'],all_actual_remote_SHA=True,release_id=release['id']))
    candidate.unlink();cleaned=True;assert not candidate.exists();budget()
    d.put(PROOF,dict(passed=True,commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(rows),release_members=len(rows),archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(ri),assets=assets,actual_remote_block_member_whole_index_SHA=True,exact_cleanup_identity=PRE['candidate'],reporting_duplicate_allocated_removed=PRE['candidate']['allocated'],new_global_credit=0,baseline_unchanged=14873092096,all_caps_unchanged=True,closed_C2192_not_reexecuted_or_requalified=True,current_source56_inventory702_inputs_and_anchors_retained=True,RAM_transport_only=True,bootstrap_precharge=PRE,original_Source_NLP_model_native_replay_scientific_audit_calls=0,formal_remaining=48,common120=dict(closed=72,whole=7,valid=53,technical=12,unexecuted=48),mechanism_gain=False,original_jobs_running=False,REVIEW_exact=True,both_locks_held=True,late_closure_LOCAL=True,created_unix=time.time()))
    print(json.dumps(dict(passed=True,release_url=release['html_url'],joint=used(),removed_reporting_allocated=PRE['candidate']['allocated'],new_global_credit=0)))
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
