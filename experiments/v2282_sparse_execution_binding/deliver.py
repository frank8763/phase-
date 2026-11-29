"""One new sparse-driver source/result delivery with sized RAM transport."""
import base64,fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md'
MARK='V2282_BOOTSTRAP ';TAG='phase-v2282-sparse-execution-binding-20261129'
PARENT='459cac0961a997628d173e0d983bf8a1240da62d'
def bootstrap():return next(json.loads(line[len(MARK):])for line in H.read_text().splitlines()if line.startswith(MARK))
pre=bootstrap()
spec=importlib.util.spec_from_file_location('V2282_sized_RAM_transport',R/'experiments/v2224_typed_virtual_history/deliver.py')
x=importlib.util.module_from_spec(spec);spec.loader.exec_module(x);d=x.d
def allocated(p):return int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])
def joint():return allocated(S)+allocated(R/'runs/v2181_combined_close_reservation')
def budget(extra=0):
    assert time.time()-pre['t']<900 and joint()+extra<=pre['j']<2097152
    assert allocated(C)<=pre['source_upper']
    assert sum(allocated(p)for p in (R/'experiments').iterdir()if p.is_dir()and p.name.startswith('v22'))<=pre['prep_v22_before']+pre['source_upper']<=4194304
def log(value):
    if 'claim'not in value:return
    code={'stage82':'S','commit82':'C','push82':'P','create82':'R','upload_SPARSE_EXECUTION_BINDING.tar.gz':'A','upload_SPARSE_EXECUTION_BINDING.INDEX.json':'I'}[value['claim']]
    p=bootstrap();assert code not in p['c'];p['c']+=code
    raw=(H.read_text().split(MARK)[0]+MARK+json.dumps(p,separators=(',',':'))+'\n').encode();assert len(raw)<=4096
    with H.open('wb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
d.log=log;d.budget=budget;x.budget=budget
original=d.gh
def gh(args,**kw):
    if kw.get('mutation'):return original(args,**kw)
    budget();p=subprocess.run([str(d.GH),*args],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'))
    assert p.returncode==0 and len(p.stdout)<=2097152,'READONLY_REMOTE_FAILURE:'+p.stderr.decode(errors='replace')[-200:]
    return p.stdout
d.gh=gh

def execute(payload):
    budget();assert bootstrap()['c']=='' and os.sched_getaffinity(0)=={5}
    report=json.loads(payload['report_raw'])
    assert report['driver_AST_erasure_exact'] and report['formal48_executed']==0 and report['scientific_admission_installed']is False
    assert d.sha(payload['prior_preimage'].encode())==pre['prior_preimage_SHA256']
    prior=base64.b64decode(payload['old_report_base64']);assert d.sha(prior)=='d4f5844716532364c1100699f9fc74a983523054c4a32cbcbba7e91637aa7a5a'
    assert d.sha(d.GH.read_bytes())=='b768184570b12536be4ac1528893f6340d1c6a7b40b56ad45bca9cd0e87ad34d'
    assert not d.call(['git','diff','--cached','--name-only']).strip()
    assert d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
    # Actual404 is mandatory; no duplicate release creation or reseal.
    lookup=subprocess.run([str(d.GH),'api','repos/'+d.REPO+'/releases/tags/'+TAG],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'))
    assert lookup.returncode!=0 and b'404'in lookup.stderr
    selected=sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]+[str(H.relative_to(R))])
    d.call(['git','add','-f','--',*selected],mutation='stage82')
    d.call(['git','-c','gc.auto=0','commit','-m','Join corrected initializer, exact capacity census and independent auditor in sparse driver'],mutation='commit82')
    head=d.call(['git','rev-parse','HEAD']).decode().strip()
    d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push82')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    rows=[];store={}
    def add(n,raw,oid=None):
        assert n not in store;store[n]=raw;r=dict(path=n,bytes=len(raw),sha256=d.sha(raw))
        if oid:r['actual_remote_git_blob_oid']=oid
        rows.append(r)
    for n in selected:
        oid=d.call(['git','rev-parse',head+':'+n]).decode().strip();local=d.call(['git','show',head+':'+n])
        b=json.loads(gh(['api','repos/'+d.REPO+'/git/blobs/'+oid]));assert b['encoding']=='base64'and b['sha']==oid
        remote=base64.b64decode(b['content']);assert remote==local and len(remote)==b['size'];add(n,remote,oid)
    for row in report['source_witnesses']:
        raw=(R/row['path']).read_bytes();assert d.sha(raw)==row['sha256']
        if row['path']not in store:add(row['path'],raw)
    prefix='runs/v2152_weekend_research_program/'
    add(prefix+'V2282_SPARSE_DRIVER_CALLSITE_CHECK.json',payload['report_raw'].encode())
    add(prefix+'V2282_ORIGINAL_V2271_REPORT.json',prior)
    add(prefix+'V2282_RECIPE_REBIND_CHECK.json',payload['recipe_check_raw'].encode())
    add(prefix+'V2282_PRIOR_HANDOFF_PREIMAGE.txt',payload['prior_preimage'].encode())
    buf=io.BytesIO()
    with gzip.GzipFile(fileobj=buf,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as tar:
            for r in rows:
                m=tarfile.TarInfo(r['path']);m.size=r['bytes'];m.mode=0o644;m.mtime=0;tar.addfile(m,io.BytesIO(store[r['path']]))
    archive=buf.getvalue();d.check(archive,rows)
    index=dict(scope='V2282_SPARSE_DRIVER_SOURCE_INTEGRATION_NOT_PHYSICAL_ADMISSION',commit=head,parent=PARENT,files=rows,archive=dict(name='SPARSE_EXECUTION_BINDING.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    body='Actual sparse driver selects corrected C2280 initializer/known field, C2275 exact prior-cleanup census and C2279 independent byte-audit plus original full auditor. Cold16KiB proof hold precedes first grant/model; resources fallback receives same rebound quota.base object. Four driver call-site edits erase to original AST. Actual C2280 six literal runner rewrites compiled for three old locked seeds give exact old structural digests; all11 recipe digests retained and fresh provenance rebound. Old admission/peer DENY remain; CPU2/active owner source guard/live dual lock FDs required.0Source/model/numerical/native/replay/scientific-audit/formal48; full init/error/record capacity, fresh actual source/external ELF closure and physical replay/scientific audit still UNQUALIFIED. PSF/PCBF join only; SCCR live186 and PRIEST orientation applicability unqualified. All raw/currentinput/anchors retained. Actual remote Gitblob and everyblock/member/whole/indexSHA; sized RAM transport/no disk duplicate/no credit. Late terminalLOCAL/no recursive seal.'
    release=json.loads(gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2282 sparse driver repair integration','-f','body='+body,'-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create82',timeout=30))
    assets=[]
    for name,raw,ctype in [('SPARSE_EXECUTION_BINDING.tar.gz',archive,'application/gzip'),('SPARSE_EXECUTION_BINDING.INDEX.json',rawindex,'application/json')]:
        a,remote=x.upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert bootstrap()['c']=='SCPRAI'
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    final=dict(state='CLOSED_SPARSE_DRIVER_REAL_REPAIR_SELECTION_SOURCE_ONLY',created_unix=time.time(),precharge_t=pre['t'],claims=bootstrap()['c'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_members=len(selected),release_members=len(rows),every_remote_block_member_whole_index_SHA=True,archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,driver_call_sites=4,initializer_exact_three_compiler_digests=True,all11_runtime_recipe_digests_unchanged=True,capacity_census_and_quota_base_same_source_binding=True,cold_independent_audit_hold=16384,PSF_PCBF_source_join_only=True,SCCR_PRIEST_NOT_integrated=True,physical_gates_unqualified=True,Source_models_native_replay_scientific_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_held=True,source_allocated=allocated(C),joint=joint(),RAM_transport_disk_copies=0,cleanup_bytes=0,new_credit=0,raw_inputs_anchors_retained=True,late_terminal_LOCAL_no_recursive_seal=True,next='Resolve full initializer/error/capture worst capacity and actual source/ELF/global closure; no software or code join is physical admission. Then actual replay/scientific auditor; SCCR live186 and PRIEST representation remain separate blockers.')
    text='# AUTHORITATIVE V2282 sparse driver selects three real repairs; SOURCE INTEGRATION CLOSED, PHYSICAL UNADMITTED\n\n'+json.dumps(final,separators=(',',':'))+'\n'
    assert len(text.encode())<=4096
    with H.open('w')as f:f.write(text);f.flush();os.fsync(f.fileno())
    budget();print(json.dumps(final,separators=(',',':')))

if __name__=='__main__':
    handles=[]
    try:
        for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);handles.append(f)
        execute(json.loads(sys.stdin.read()))
    except BaseException as e:
        print(json.dumps(dict(passed=False,error=repr(e),claims=bootstrap()['c'],no_blind_retry=True)));raise
    finally:
        for f in handles:f.close()
