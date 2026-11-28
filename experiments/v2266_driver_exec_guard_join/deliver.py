"""One derived-code/compiler evidence closure, RAM only, no physical Source."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2266_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2266-driver-exec-guard-join-20261129';PARENT='d0a2ed395a6e3be4ba41bc641eb372c245699c8e'
sp=importlib.util.spec_from_file_location('V2266_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d

def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
    assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
    assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=524288

def log(value):
    if 'claim'not in value:return
    claim=value['claim'];codes={'stage66':'S','commit66':'C','push66':'P','create66':'R','upload_DERIVED_RUNTIME_CODE.tar.gz':'A','upload_DERIVED_RUNTIME_CODE.INDEX.json':'I'};assert claim in codes
    b=bootstrap();assert codes[claim]not in b['c'];b['c']+=codes[claim];text=H.read_text();prefix=text[:text.index(MARK)];raw=(prefix+MARK+json.dumps(b,separators=(',',':'))+'\n').encode();assert len(raw)<=4096
    with H.open('wb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
d.log=log;d.budget=budget;x.budget=budget;original=d.gh;os.environ['GODEBUG']='http2client=0'
def gh(args,**kw):
    if kw.get('mutation'):return original(args,**kw)
    budget();q=subprocess.run([str(d.GH),*args],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'));assert q.returncode==0 and len(q.stdout)<=2097152;return q.stdout
d.gh=gh

def selected():
    names=['PROTOCOL.md','driver.py','context.py','entry.py','history_binding.py','exec_guard.py','code_identity.py','source_session.py','recipe_namespace.py','inspect_join.py','deliver.py']
    return sorted([str((C/n).relative_to(R))for n in names]+[str(H.relative_to(R))])

def prepare():
    assert not bootstrap()['c']and not d.call(['git','diff','--cached','--name-only']).strip()
    assert d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
    d.call(['git','add','-f','--',*selected()],mutation='stage66');d.call(['git','-c','gc.auto=0','commit','-m','Join source guard lifetime and checked history code into dormant original32 driver'],mutation='commit66')
    head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push66')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in selected()])))
def finish():
    supplied=json.loads(sys.argv[2]);assert supplied['tag']==TAG and supplied['connector_actual404']is True
    assert bootstrap()['c']=='SCP'
    head=d.call(['git','rev-parse','HEAD']).decode().strip();assert supplied['commit']==head and d.call(['git','rev-parse','HEAD^']).decode().strip()==PARENT
    assert set(selected())=={v['path']for v in supplied['remote_rows']}
    rows=[];store={}
    def add(name,raw,**kw):
        if name in store:assert store[name]==raw;return
        store[name]=raw;rows.append(dict(path=name,bytes=len(raw),sha256=d.sha(raw),**kw))
    for row in supplied['remote_rows']:
        raw=d.call(['git','show',head+':'+row['path']]);assert raw==row['content'].encode();assert row['oid']==d.call(['git','rev-parse',head+':'+row['path']]).decode().strip();add(row['path'],raw,actual_remote_git_blob_oid=row['oid'])
    git_count=len(rows);report=supplied['report'];assert report['source_join_checks_passed']and report['guard_installed']is False
    assert report['actual_context_Deny_calls']==['owner','peer']
    payload=json.dumps(report,separators=(',',':')).encode()+b'\n'
    report_name='runs/v2152_weekend_research_program/V2266_DRIVER_EXEC_GUARD_JOIN.json';add(report_name,payload,Release_only_RAM_generated_report=True,never_local_file=True)
    add('runs/v2152_weekend_research_program/V2266_PARENT_RECIPE_RECORD.json',json.dumps(supplied['parent_report'],separators=(',',':')).encode()+b'\n',inherited_closed_V2265_record_NOT_recomputed=True,never_local_file=True)
    extras={str(p.relative_to(R)):None for p in C.glob('*.py')}
    extras.update(report['recipe_manifest']['input_SHA256'])
    for n in ['entry.py','context.py','driver.py','history_binding.py']:
        extras['experiments/v2261_protected_driver_close/'+n]=None
    for name,h in sorted(extras.items()):
        q=R/name;assert q.is_file()and not q.is_symlink();raw=q.read_bytes()
        if h is not None:assert d.sha(raw)==h
        add(name,raw,actual_original_input_or_unchanged_driver_source=True)
    history=H.read_bytes();add('runs/v2152_weekend_research_program/V2266_MUTABLE_HANDOFF_PREIMAGE.txt',history,complete_actual_preimage=True,never_local_file=True)
    b=io.BytesIO()
    with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as t:
            for row in rows:
                member=tarfile.TarInfo(row['path']);member.size=row['bytes'];member.mode=0o644;member.mtime=0;t.addfile(member,io.BytesIO(store[row['path']]))
    archive=b.getvalue();d.check(archive,rows)
    index=dict(scope='V2266_COMPILER_SOURCE_BINDING_NOT_RUNTIME_OR_PHYSICAL_QUALIFICATION',commit=head,parent=PARENT,files=rows,archive=dict(name='DERIVED_RUNTIME_CODE.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2266 dormant driver source-guard lifetime join','-f','body=New actual original32 dormant driver namespace integrates source/derived-code guard lease from entry before CPU policy/history/runtime/initializer through recording/replay/auditor/result and restores in outer finally. Dynamic context.load checks active source pins; original history function constructed by checked exact-code API. Fresh source-pinned namespace/boot/clocks and seven distinct independent gate records required; synthetic/dummy-only cannot satisfy records. These checks create no gate evidence; original context/driver/peer DENY retained.52compiledmodules43unchanged before late helper; whole driver/context/entry/history AST exact after declared namespace/hook erasure. Actual new context owner and peer refusal calls, no numerical imports. Nine closed compiler bodies unchanged/unrebuilt; only namespace-sensitive original audit prefix recompiled to genuinely new driver filename with exact prefix seam, one code-identity positive. Guard NOT installed/admitted, no Source/model/DLL/native/IO/replay/scientific audit/formal48. Other FunctionType/global rebindings, external packages/data/ELF/constructors and original capture/error/init/replay/auditor qualification remain. All source/report/parent record and complete previous handoff actual remote Gitblob plus every Release block/member/whole/index SHA. RAMonly zero new S2152 allocation, original512KiB source precharge inside4MiB, cleanup0/credit0/allanchors kept. Terminal/latest/current laterLOCAL/no recursive seal','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create66',timeout=30))
    assets=[]
    for name,raw,ctype in [('DERIVED_RUNTIME_CODE.tar.gz',archive,'application/gzip'),('DERIVED_RUNTIME_CODE.INDEX.json',rawindex,'application/json')]:
        a,remote=x.upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/n).read_bytes())==h for n,h in report['input_SHA256'].items())
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    final=dict(state='CLOSED_DRIVER_EXEC_GUARD_SOURCE_JOIN_NOT_ADMITTED',precharge=dict(created_unix=pre['t'],joint_before=pre['j'],maximum_added_allocated=0,prep_source_upper=524288,maximum_scope_seconds=900),claims=bootstrap()['c'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=git_count,release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,report_member=report_name,report_sha256=d.sha(payload),compiled_modules=report['compiled_modules'],unchanged_original32_modules=report['unchanged_original32_modules'],driver_entry_context_history_AST_erasures_exact=True,actual_new_context_Deny_calls=report['actual_context_Deny_calls'],guard_lifetime_source_join_implemented=True,independent_gate_record_slots=7,namespace_audit_compilation_only=report['namespace_relocation'],inherited_compiler_bodies_not_retested=9,guard_installed=False,full_runtime_closure_qualified=False,original_model_factory_runner_predictor_history_auditor_calls=0,source_numeric_native_IO_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_sources_retained=True,cleanup_bytes=0,new_global_credit=0,late_checkpoint_LOCAL=True,created_unix=time.time(),next='Complete genuine constructor/global-FunctionType/data/ELF source closure and independent recording/worst-capacity/initializer/replay/auditor evidence; then actual fresh scientific source and bounded original capability, never activate from source/unit checks')
    text='# AUTHORITATIVE V2266 actual dormant driver source-guard lifetime join REMOTE CLOSED; NO admission\n\n'+json.dumps(final,separators=(',',':'))+'\n\nV2266_CHECKPOINT is this sameblock terminal record. New actual driver entry leases guard before CPU/history/runtime/factory through capture/replay/auditor/result with finally restore; context.load pin hook and original-history checked constructor.52compiled43unchanged, complete driver/entry/context/history AST equivalence after declared erasures. Actual context owner+peer DENY called; no numerical import.9closed recipe bodies not rebuilt; only1new namespace-sensitive original audit prefix compilation/identity positive. Seven independently qualified frozen gate slots are prerequisites, not evidence created by flags. Guard NOT installed/runtime NOT qualified; actual full Source/constructor/data/ELF/recording/worstcapacity/error/init/replay-auditor still required. Report/allsource/parent record/full previous handoff actual verified Release members.0Source/model/DLL/numeric/native/IO/replay/audit/formal48;120/20/new8 unchanged. MondayNov30neworiginal07/finish09 delegation continues; terminalCURRENT-LATEST/research laterLOCAL/no recursion.\n'
    assert len(text.encode())<=4096
    with H.open('w')as f:f.write(text);f.flush();os.fsync(f.fileno())
    budget();print(json.dumps(dict(passed=True,release_id=release['id'],members=len(rows),joint=joint(),guard_installed=False)))
if __name__=='__main__':
    fs=[]
    try:
        assert os.sched_getaffinity(0)=={5}
        for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);fs.append(f)
        {'prepare':prepare,'finish':finish}[sys.argv[1]]()
    except BaseException as e:
        print(json.dumps(dict(passed=False,error=repr(e),no_blind_retry=True)));raise SystemExit(1)
    finally:
        for f in fs:f.close()
