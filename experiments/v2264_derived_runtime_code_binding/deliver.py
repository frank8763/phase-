"""One derived-code/compiler evidence closure, RAM only, no physical Source."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2264_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2264-derived-runtime-code-20261129';PARENT='225d5f11ad61023e43c7c39fae7a3395c53b930f'
sp=importlib.util.spec_from_file_location('V2264_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d

def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
    assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
    assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=262144

def log(value):
    if 'claim'not in value:return
    claim=value['claim'];codes={'stage64':'S','commit64':'C','push64':'P','create64':'R','upload_DERIVED_RUNTIME_CODE.tar.gz':'A','upload_DERIVED_RUNTIME_CODE.INDEX.json':'I'};assert claim in codes
    b=bootstrap();assert codes[claim]not in b['c'];b['c']+=codes[claim];text=H.read_text();prefix=text[:text.index(MARK)];raw=(prefix+MARK+json.dumps(b,separators=(',',':'))+'\n').encode();assert len(raw)<=4096
    with H.open('wb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
d.log=log;d.budget=budget;x.budget=budget;original=d.gh;os.environ['GODEBUG']='http2client=0'
def gh(args,**kw):
    if kw.get('mutation'):return original(args,**kw)
    budget();q=subprocess.run([str(d.GH),*args],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'));assert q.returncode==0 and len(q.stdout)<=2097152;return q.stdout
d.gh=gh

def selected():return sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]+[str(H.relative_to(R))])
def prepare():
    assert not bootstrap()['c']and not d.call(['git','diff','--cached','--name-only']).strip()
    assert d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
    d.call(['git','add','-f','--',*selected()],mutation='stage64');d.call(['git','-c','gc.auto=0','commit','-m','Bind exact derived owner and cache compiler fragments with canonical code identity'],mutation='commit64')
    head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push64')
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
    git_count=len(rows);report=supplied['report'];assert report['compiler_and_guard_checks_passed']and report['compiler_attempts']==2 and report['guard_installed']is False
    payload=json.dumps(dict(final_compiler_guard_report=report,first_failed_guard_readout=supplied['first_failure'],separate_plain_language_marshal_canary=supplied['canary']),separators=(',',':')).encode()+b'\n'
    report_name='runs/v2152_weekend_research_program/V2264_DERIVED_RUNTIME_CODE.json';add(report_name,payload,Release_only_RAM_generated_report=True,never_local_file=True)
    for name,text in supplied['first_sources'].items():add('runs/v2152_weekend_research_program/V2264_FIRST_SOURCES/'+Path(name).name,text.encode(),first_failed_implementation_exact=True,never_local_file=True)
    for name,h in report['input_SHA256'].items():
        p=R/name;assert p.is_file()and not p.is_symlink();raw=p.read_bytes();assert d.sha(raw)==h;add(name,raw,actual_original_input_source=True)
    history=H.read_bytes();add('runs/v2152_weekend_research_program/V2264_MUTABLE_HANDOFF_PREIMAGE.txt',history,complete_actual_preimage=True,never_local_file=True)
    b=io.BytesIO()
    with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as t:
            for row in rows:
                member=tarfile.TarInfo(row['path']);member.size=row['bytes'];member.mode=0o644;member.mtime=0;t.addfile(member,io.BytesIO(store[row['path']]))
    archive=b.getvalue();d.check(archive,rows)
    index=dict(scope='V2264_COMPILER_SOURCE_BINDING_NOT_RUNTIME_OR_PHYSICAL_QUALIFICATION',commit=head,parent=PARENT,files=rows,archive=dict(name='DERIVED_RUNTIME_CODE.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2264 exact derived owner and cache code binding','-f','body=Actual compiler/source recipes for three observed runtime exec fragments: exact one-edit disabled owner plus exact original CacheOnly transformer AST/counts/signature-return preservation for planner and fast library. Compiled original code only, never executed original owner/library/numeric/model/DLL functions. Module-byte/exact structural compiled-code guard implemented but NOT installed/admitted. First marshal-based owner positive failed; FIRST four sources and traceback retained, separate plain-language marshal reference canary did not reproduce a change and precise root cause remains unknown. One preregistered identity revision to canonical typed structural code/constant/filename/line/exception fields; same clock, second/final compiler readout passed4positives9negatives plus language reference/marshal-roundtrip and changed constant controls. No third attempt, Source/model/FFI/physics/replay/audit/formal48 execution. External packages/data/ELF/constructor/source-full/error/init/auditor gates remain. RAM-only every actual Gitblob and Release block/member/whole/index SHA; existing LATEST4KiB compact bootstrap to terminal checkpoint/0newSallocation, full prior preimage retained, cleanup0/credit0/allanchors kept. Late terminal/current status LOCAL/no recursion.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create64',timeout=30))
    assets=[]
    for name,raw,ctype in [('DERIVED_RUNTIME_CODE.tar.gz',archive,'application/gzip'),('DERIVED_RUNTIME_CODE.INDEX.json',rawindex,'application/json')]:
        a,remote=x.upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    assert all(d.sha((R/n).read_bytes())==h for n,h in report['input_SHA256'].items())
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    final=dict(state='CLOSED_DERIVED_CODE_COMPILER_ONLY_NOT_RUNTIME_QUALIFIED',precharge=dict(created_unix=pre['t'],joint_before=pre['j'],maximum_added_allocated=0,prep_source_upper=262144,maximum_scope_seconds=900),claims=bootstrap()['c'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=git_count,release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,report_member=report_name,report_sha256=d.sha(payload),compiler_attempts=2,first_failed_sources_and_traceback_retained=True,first_marshal_cause_unknown=True,structural_identity_revision=True,derived_recipes=[[r['role'],r['code_sha256']]for r in report['recipes']],positive=4,negative=9,structural_language_canaries=True,guard_installed=False,full_runtime_closure_qualified=False,original_owner_or_library_functions_executed=0,source_model_DLL_numeric_native_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_sources_retained=True,cleanup_bytes=0,new_global_credit=0,late_checkpoint_LOCAL=True,created_unix=time.time(),next='Integrate guard in complete fresh admitted import lifecycle, bind deferred constructor/config/ELF and cached aliases, full worst-case capture/error/initializer plus original replay-independent-auditor before scientific physical Source')
    text='# AUTHORITATIVE V2264 exact derived-code compiler evidence REMOTE CLOSED; guard/runtime/physics UNQUALIFIED\n\n'+json.dumps(final,separators=(',',':'))+'\n\nV2264_CHECKPOINT is this sameblock terminal record. Compiler-only three exact original source recipes,4positive9negative; original functions not executed. First guard failure+FIRST sources retained; specific marshal cause unknown, same-clock one structural identity revision passed, no third attempt. Guard implemented NOT installed/admitted; external packages/data/ELF/constructors/full Source/error/init/replay-auditor remain. Full report/input/FIRST sources/previous mutable handoff actual verified Release members.0Source/numeric/model/native/replay/audit/formal48;120/20/new8 unchanged. MondayNov30neworiginal07/finish09 delegation continues. Terminal CURRENT/LATEST/research laterLOCAL/no recursion.\n'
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
