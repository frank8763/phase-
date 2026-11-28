"""One source graph evidence closure, no scientific Source or physical admission."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2263_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2263-ordered-runtime-call-binding-20261129';PARENT='94226bb8de1b85c4598f9a7a39ad497bc8ae5605'
spec=importlib.util.spec_from_file_location('V2263_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(spec);spec.loader.exec_module(x);d=x.d

def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
    assert joint()+extra<=pre['joint_before']<2097152 and time.time()-pre['created_unix']<900
    assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=pre['prep_source_upper']
def log(value):
    if 'claim'not in value:return
    v=bootstrap();v['claims'].append(value['claim']);text=H.read_text();prefix=text[:text.index(MARK)];raw=(prefix+MARK+json.dumps(v,separators=(',',':'))+'\n').encode();assert len(raw)<=4096
    with H.open('wb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
d.log=log;d.budget=budget;x.budget=budget;original=d.gh;os.environ['GODEBUG']='http2client=0'
def gh(args,**kw):
    if kw.get('mutation'):return original(args,**kw)
    budget();q=subprocess.run([str(d.GH),*args],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'));assert q.returncode==0 and len(q.stdout)<=2097152;return q.stdout
d.gh=gh

def selected():return sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]+[str(H.relative_to(R))])
def prepare():
    assert not bootstrap()['claims']and not d.call(['git','diff','--cached','--name-only']).strip()
    assert d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
    d.call(['git','add','-f','--',*selected()],mutation='stage63');d.call(['git','-c','gc.auto=0','commit','-m','Bind ordered runtime calls, spec loaders and inherited source subset before imports'],mutation='commit63')
    head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push63')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in selected()])))
def finish():
    supplied=json.loads(sys.argv[2]);assert supplied['tag']==TAG and supplied['connector_actual404']is True
    assert bootstrap()['claims'].count('push63')==1
    head=d.call(['git','rev-parse','HEAD']).decode().strip();assert supplied['commit']==head and d.call(['git','rev-parse','HEAD^']).decode().strip()==PARENT
    assert set(selected())=={v['path']for v in supplied['remote_rows']}
    rows=[];store={}
    def add(name,raw,**kw):
        if name in store:assert store[name]==raw;return
        store[name]=raw;rows.append(dict(path=name,bytes=len(raw),sha256=d.sha(raw),**kw))
    for row in supplied['remote_rows']:
        raw=d.call(['git','show',head+':'+row['path']]);assert raw==row['content'].encode();assert row['oid']==d.call(['git','rev-parse',head+':'+row['path']]).decode().strip();add(row['path'],raw,actual_remote_git_blob_oid=row['oid'])
    git_count=len(rows);report=supplied['report'];delta=supplied['delta']
    assert report['walk_completed']and report['full_runtime_closure_qualified']is False
    payload=json.dumps(dict(ordered_actual_call_graph=report,real_inherited_manifest_reconciliation=delta),separators=(',',':')).encode()+b'\n'
    report_name='runs/v2152_weekend_research_program/V2263_ORDERED_RUNTIME_BINDING.json';add(report_name,payload,Release_only_RAM_generated_report=True,never_local_file=True)
    pin={**report['nodes'],**report['config_resources']}
    for row in delta['source_chain']:pin[row['path']]=row
    helper='experiments/v2262_runtime_import_binding/import_graph.py';raw=(R/helper).read_bytes();pin[helper]=dict(sha256=d.sha(raw))
    for name,row in sorted(pin.items()):
        q=R/name;assert q.is_file()and not q.is_symlink();raw=q.read_bytes();assert d.sha(raw)==row['sha256'];add(name,raw,actual_saved_source_config_or_manifest=True)
    history=H.read_bytes();add('runs/v2152_weekend_research_program/V2263_MUTABLE_HANDOFF_PREIMAGE.txt',history,complete_actual_preimage=True,never_local_file=True)
    b=io.BytesIO()
    with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as t:
            for row in rows:
                member=tarfile.TarInfo(row['path']);member.size=row['bytes'];member.mode=0o644;member.mtime=0;t.addfile(member,io.BytesIO(store[row['path']]))
    archive=b.getvalue();d.check(archive,rows)
    index=dict(scope='V2263_ACTUAL_SOURCE_SYMBOLIC_GRAPH_NOT_RUNTIME_QUALIFICATION',commit=head,parent=PARENT,files=rows,archive=dict(name='RUNTIME_IMPORT_BINDING.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2263 ordered runtime calls and source subset','-f','body=New symbolic interpreter models actual runtime bind/science/configure_owner call order, spec creation/module/exec stages, registration and cache aliases plus sys.path slice save/restore. No target Python or numerical code executed. One ordered source readout resolves63nodes607edges with zero unresolved named imports in this declared plan, including actual v997 and config. General derived owner exec remains unqualified; constructors/class imports/ELF/conditional branches and scientific model/error/init/replay audit still open. Real inherited saved56manifest chain29707logical rows reconciled against71actual SHA subset: exactly four missing rows, no changed rows; do not interpret this as all future runtime closure. Preflight API reports all missing/changed rows before import and rejects wrong cached alias path/SHA and omitted source. One cached-source positive and3stand-in negatives; no physical Source/query/task or old qualification invoked. All report/source/config/manifest bytes actually remotely verified; RAM transport, zero new S2152 allocation, full mutable handoff preimage before sameblock terminal checkpoint, cleanup0/globalcredit0/allanchors retained. Original48 tasks and mechanism outcomes unchanged. Terminal checkpoint and later status LOCAL/no recursive seal','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create63',timeout=30))
    assets=[]
    for name,raw,ctype in [('RUNTIME_IMPORT_BINDING.tar.gz',archive,'application/gzip'),('RUNTIME_IMPORT_BINDING.INDEX.json',rawindex,'application/json')]:
        a,remote=x.upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    for name,row in pin.items():assert d.sha((R/name).read_bytes())==row['sha256']
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    final=dict(state='CLOSED_ORDERED_SOURCE_SUBSET_NOT_RUNTIME_QUALIFIED',precharge=pre,claims=bootstrap()['claims'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=git_count,release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,report_member=report_name,report_sha256=d.sha(payload),ordered_nodes=len(report['nodes']),ordered_edges=len(report['edges']),unresolved_named_imports=len(report['unresolved']),selected_actual_AST_call_edges=[[v['function'],v['line'],v['definition_line']]for v in report['selected_real_call_sequence']],derived_exec_fragments=len(report['derived_exec_fragments']),deferred_scopes=len(report['deferred']),current_actual_subset_SHA=delta['current_subset_all_actual_SHA_checked'],inherited_logical_members=delta['inherited_logical_members'],inherited_manifest_chain=len(delta['source_chain']),missing_source_rows=list(delta['real_saved_manifest_reconciliation']['missing']),changed_source_rows=len(delta['real_saved_manifest_reconciliation']['changed']),cache_positive=delta['cached_alias_positive'],cache_or_omission_negatives=delta['cache_or_omission_negatives'],full_runtime_closure_qualified=False,source_model_numeric_native_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_anchors_sources_retained=True,cleanup_bytes=0,new_global_credit=0,late_checkpoint_LOCAL=True,created_unix=time.time(),next='Bind derived owner exec and cached-library AST fragments, constructor/class imports and actual data/ELF, complete full capture capacity/error/initializer/replay-auditor before new scientific Source; this71-row subset is not full runtime qualification')
    text='# AUTHORITATIVE V2263 ordered runtime import/call/source subset REMOTE CLOSED; full runtime UNQUALIFIED\n\n'+json.dumps(final,separators=(',',':'))+'\n\nV2263_CHECKPOINT is this same-block terminal record. New interpreter follows actual bind/science/configure_owner with AST-derived lines and spec execution plus sys.path restore.63nodes607edges/0named-import gaps in declared plan; exact71source rows checked against56inherited manifests,4missing/no changed. This is source evidence, not original code execution or physics. One general derived exec and constructor/class/conditional/ELF/model/error/init/replay-auditor closure remain. Full report/exact source+config+manifest and prior mutable handoff are verified Release members. No formal48 executed; common120/mechanism20/new8 unchanged. MondayNov30neworiginal07/finish09 delegation continues. V2261driver/V2260IO stayclosed. Terminal CURRENT/LATEST/research laterLOCAL/no recursion.\n'
    assert len(text.encode())<=4096
    with H.open('w')as f:f.write(text);f.flush();os.fsync(f.fileno())
    budget();print(json.dumps(dict(passed=True,release_id=release['id'],members=len(rows),joint=joint(),full_runtime_closure_qualified=False)))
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
