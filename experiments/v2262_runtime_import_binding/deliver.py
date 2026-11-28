"""One source graph evidence closure, no scientific Source or physical admission."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2262_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2262-runtime-import-binding-20261129';PARENT='8c57fd32cba58c377eb41da9dc1c5dc4a7a60108'
spec=importlib.util.spec_from_file_location('V2262_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(spec);spec.loader.exec_module(x);d=x.d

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
    d.call(['git','add','-f','--',*selected()],mutation='stage62');d.call(['git','-c','gc.auto=0','commit','-m','Record actual ordered runtime source graph and unresolved dynamic dependency gaps'],mutation='commit62')
    head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push62')
    assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
    print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in selected()])))
def finish():
    supplied=json.loads(sys.argv[2]);assert supplied['tag']==TAG and supplied['connector_actual404']is True
    assert bootstrap()['claims'].count('push62')==1
    head=d.call(['git','rev-parse','HEAD']).decode().strip();assert supplied['commit']==head and d.call(['git','rev-parse','HEAD^']).decode().strip()==PARENT
    assert set(selected())=={v['path']for v in supplied['remote_rows']}
    rows=[];store={}
    def add(name,raw,**kw):
        if name in store:assert store[name]==raw;return
        store[name]=raw;rows.append(dict(path=name,bytes=len(raw),sha256=d.sha(raw),**kw))
    for row in supplied['remote_rows']:
        raw=d.call(['git','show',head+':'+row['path']]);assert raw==row['content'].encode();assert row['oid']==d.call(['git','rev-parse',head+':'+row['path']]).decode().strip();add(row['path'],raw,actual_remote_git_blob_oid=row['oid'])
    git_count=len(rows);first=supplied['first'];second=supplied['supplement'];required=supplied['required']
    assert first['walk_completed']and first['full_runtime_closure_qualified']is False and second['prefix_walk_NOT_repeated']is True
    payload=json.dumps(dict(first=first,literal_loader_supplement=second,required_original_chain_witnesses=required),separators=(',',':')).encode()+b'\n'
    report_name='runs/v2152_weekend_research_program/V2262_RUNTIME_IMPORT_EVIDENCE.json';add(report_name,payload,Release_only_RAM_generated_report=True,never_local_file=True)
    pin={**first['nodes'],**second['nodes'],**first['config_resources'],**second['config_resources']}
    for row in required:pin[row['path']]=row
    for name,row in sorted(pin.items()):
        p=R/name;assert p.is_file()and not p.is_symlink();raw=p.read_bytes();assert d.sha(raw)==row['sha256'];add(name,raw,actual_saved_source_or_literal_resource=True)
    history=H.read_bytes();add('runs/v2152_weekend_research_program/V2262_MUTABLE_HANDOFF_PREIMAGE.txt',history,complete_actual_preimage=True,never_local_file=True)
    b=io.BytesIO()
    with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w|')as t:
            for row in rows:
                member=tarfile.TarInfo(row['path']);member.size=row['bytes'];member.mode=0o644;member.mtime=0;t.addfile(member,io.BytesIO(store[row['path']]))
    archive=b.getvalue();d.check(archive,rows)
    index=dict(scope='V2262_ACTUAL_SOURCE_SYMBOLIC_GRAPH_NOT_RUNTIME_QUALIFICATION',commit=head,parent=PARENT,files=rows,archive=dict(name='RUNTIME_IMPORT_BINDING.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
    rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(archive)+len(rawindex)<=2097152
    release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2262 rooted runtime import source evidence','-f','body=Actual new dormant runtime roots source-only ordered symbolic graph, plus separately preregistered conservative literal spec/load reachability supplement. First prefix graph misses raw spec loaders and retains its incomplete38nodes/one unresolved named import/11deferred scopes; no first-walk rerun or claimed runtime completeness. Supplement adds literal possibly-deferred targets but does not resolve their bare imports. Explicit original geometry/full_route/v997/v968 and RESPONSE_PARAMETERS SHA AST witnesses retained to prevent one-file blind retry of old V2185. Exact all sources/configs and full generated graph retained, no repository/numeric/model/native execution. No scientific Source/physical/replay/audit/formal48 completed. Existing LATEST4KiB allocation only, precharge and full mutable preimage retained before terminal sameblock checkpoint. RAM transport every actual remote Gitblob and Release block/member/whole/index SHA; cleanup0/globalcredit0/allanchors kept; full runtime aliases/call/ELF/error/init/recording/audit qualification remains pending.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create62',timeout=30))
    assets=[]
    for name,raw,ctype in [('RUNTIME_IMPORT_BINDING.tar.gz',archive,'application/gzip'),('RUNTIME_IMPORT_BINDING.INDEX.json',rawindex,'application/json')]:
        a,remote=x.upload(release,name,raw,ctype)
        if name.endswith('.tar.gz'):d.check(remote,rows)
        assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
    for name,row in pin.items():assert d.sha((R/name).read_bytes())==row['sha256']
    assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    final=dict(state='CLOSED_SOURCE_GRAPH_INCOMPLETE_NOT_QUALIFIED',precharge=pre,claims=bootstrap()['claims'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=git_count,release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,report_member=report_name,report_sha256=d.sha(payload),prefix_nodes=len(first['nodes']),prefix_edges=len(first['edges']),prefix_unresolved=len(first['unresolved']),prefix_deferred=len(first['deferred']),supplement_nodes=len(second['nodes']),supplement_edges=len(second['edges']),supplement_unresolved_loader_expressions=len(second['unresolved_loader_expressions']),literal_config_resources=len(second['config_resources']),required_chain_witnesses=len(required),first_walk_repeated=False,first_spec_loader_omission_preserved=True,full_runtime_closure_qualified=False,source_model_numeric_native_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_anchors_sources_retained=True,cleanup_bytes=0,new_global_credit=0,late_checkpoint_LOCAL=True,created_unix=time.time(),next='Bind named imports of literal-added modules and actual deferred configure_owner/runtime.bind calls, correct import alias/cache order and guard exec fragments/data/ELF before scientific source; not another one-file query retry')
    text='# AUTHORITATIVE V2262 source import evidence REMOTE CLOSED; full runtime binding remains incomplete\n\n'+json.dumps(final,separators=(',',':'))+'\n\nV2262_CHECKPOINT is this same-block terminal record. Full graph and source/config bytes plus complete prior mutable handoff are actual verified Release members. No physical admission or formal task execution. MondayNov30 neworiginal07/finish09; delegation continues. V2261 driver protected close source and V2260 filesystem4/4 stay closed, no reruns. Full source/model/error/initializer/replay-independent-auditor gates remain. Terminal CURRENT/LATEST/research are later LOCAL, no recursive seal.\n'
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
