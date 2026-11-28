"""Retain full dormant namespace with checked factory and scan capture lifecycle join, once."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2271_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2271-joined-driver-namespace-20261129';PARENT='b9c96eddd9ca0eee136083589d56882574c75236'
sp=importlib.util.spec_from_file_location('V2271_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d

def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=393216
 assert sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in (R/'experiments').iterdir()if p.is_dir()and p.name.startswith('v22'))<=pre['prep_v22_before']+pre['source_upper']<=4194304

def log(value):
 if 'claim'not in value:return
 codes={'stage71':'S','commit71':'C','push71':'P','create71':'R','upload_JOINED_DRIVER_NAMESPACE.tar.gz':'A','upload_JOINED_DRIVER_NAMESPACE.INDEX.json':'I'};code=codes[value['claim']];b=bootstrap();assert code not in b['c'];b['c']+=code
 raw=(H.read_text().split(MARK)[0]+MARK+json.dumps(b,separators=(',',':'))+'\n').encode();assert len(raw)<=4096
 with H.open('wb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
d.log=log;d.budget=budget;x.budget=budget;original=d.gh;os.environ['GODEBUG']='http2client=0'
def gh(args,**kw):
 if kw.get('mutation'):return original(args,**kw)
 budget();q=subprocess.run([str(d.GH),*args],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'));assert q.returncode==0 and len(q.stdout)<=2097152;return q.stdout
d.gh=gh

def selected():return sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md','.json'}]+[str(H.relative_to(R))])
def prepare():
 assert not bootstrap()['c'] and not d.call(['git','diff','--cached','--name-only']).strip()
 assert d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
 d.call(['git','add','-f','--',*selected()],mutation='stage71');d.call(['git','-c','gc.auto=0','commit','-m','Join checked initializer and scan recording lifecycle in dormant driver namespace'],mutation='commit71')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push71')
 assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
 print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in selected()])))
def finish():
 supplied=json.loads(sys.argv[2]);report=supplied['report'];assert supplied['tag']==TAG and supplied['connector_actual404']is True and bootstrap()['c']=='SCP'
 head=d.call(['git','rev-parse','HEAD']).decode().strip();assert supplied['commit']==head and d.call(['git','rev-parse','HEAD^']).decode().strip()==PARENT
 assert set(selected())=={r['path']for r in supplied['remote_rows']};rows=[];store={}
 def add(n,raw,oid=None):
  assert n not in store;store[n]=raw;r=dict(path=n,bytes=len(raw),sha256=d.sha(raw))
  if oid:r['actual_remote_git_blob_oid']=oid
  rows.append(r)
 for row in supplied['remote_rows']:
  raw=d.call(['git','show',head+':'+row['path']]);assert raw==row['content'].encode()and row['oid']==d.call(['git','rev-parse',head+':'+row['path']]).decode().strip();add(row['path'],raw,row['oid'])
 for w in report['source_witnesses']:
  raw=(R/w['path']).read_bytes();assert d.sha(raw)==w['sha256']
  if w['path'] not in store:add(w['path'],raw)
 add('runs/v2152_weekend_research_program/V2271_JOINED_DRIVER_NAMESPACE.json',json.dumps(report,separators=(',',':')).encode()+b'\n')
 add('runs/v2152_weekend_research_program/V2271_PRIOR_HANDOFF_PREIMAGE.txt',supplied['prior_preimage'].encode())
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    member=tarfile.TarInfo(row['path']);member.size=row['bytes'];member.mode=0o644;member.mtime=0;tar.addfile(member,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2271_JOINED_DRIVER_NAMESPACE_ACTUAL_CADENCE_NEGATIVE',commit=head,parent=PARENT,files=rows,archive=dict(name='JOINED_DRIVER_NAMESPACE.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))]);rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2271 complete dormant driver source join','-f','body=New complete dormant driver namespace joins prior checked initializer and scan frontier: driver selects new physical_binding and scene factory alias, temporary factory carries exact ContextReady plus active-guard partial initializer, scene alias finally restoration preserved; original arena and cases byte exact. Entry guard lifetime through capture/replay/audit retained; source session expects11recipes. Scan poison also blocks errorstop entry; outer navigation refusals still keep original200tail and2200goal/segment gates.57modules compiled before IO helper/43parent modules unchanged; source AST erasure checks and actual new context owner-peer DENY only. Inherit11closed recipes, only generic audit compiler filename changes and recompile1; other10code digests unchanged, no old compiler/scan matrix rerun.0Source/numeric/model/initializer/native/physicalbinding/scan/replay/audit/formal48; guard not installed, full capacity/error/init/source/dataELF/global/replay-auditor evidence remains unqualified. All own code-config-protocol in actual selectedGit and Release plus report/source witnesses/full prior handoff, every actual remote Gitblob-block-member-whole-index SHA. RAMonly/0newS allocation-cleanup-credit, original4MiB source pool census precharged, no cap reset; terminal laterLOCAL/no recursive seal','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create71',timeout=30))
 assets=[]
 for name,raw,ctype in [('JOINED_DRIVER_NAMESPACE.tar.gz',archive,'application/gzip'),('JOINED_DRIVER_NAMESPACE.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert report['actual_driver_source_joins_checked']is True and report['actual_new_context_Deny_calls']==['owner','peer'] and report['only_generic_namespace_code_digest_changed']is True and report['guard_installed']is False
 assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 final=dict(state='CLOSED_JOINED_DORMANT_DRIVER_NAMESPACE_NOT_PHYSICAL',precharge=pre,commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(supplied['remote_rows']),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,driver_scene_physical_session_gate_AST_erasures_exact=True,shared_arena_cases_byte_exact=True,compiled_modules_before_IO_helper=57,unchanged_parent_modules=43,actual_new_context_Deny_calls=['owner','peer'],checked_factory_and_scan_frontier_selected_in_new_source=True,scan_poison_blocks_errorstop_entry=True,active_recipes=11,only_generic_namespace_recompiled=1,inherited_code_digests_unchanged_not_retested=10,actual_factory_physicalbinding_scan_original_methods_called=0,guard_installed=False,full_runtime_qualified=False,source_model_numeric_native_IOfixture_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_retained=True,cleanup_bytes=0,new_global_credit=0,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),next='Actual constructor-global-dataELF closure and complete all-in capture capacity/error/initializer/replay-auditor qualification before any new Source/plant; this full dormant source join is not a qualified physical owner')
 text='# AUTHORITATIVE V2271 complete dormant driver source join REMOTE CLOSED; original plant admission DENIED\n\n'+json.dumps(final,separators=(',',':'))+'\n\nNew namespace selects checked initializer through new physical/scene binding, temporary factory alias has same ContextReady and active-guard partial; bind_scene finally restoration and arena/cases exact. Scan frontier charge/check/seal joins retained, scan poison now also refuses errorstop entry. Driver/owner/peer stillDENY, guardOFF.57modules compiled beforeIOhelper/43unchanged/ASTerasures exact/actual2contextDENY calls;11inheritedrecipes, genericfilename-only1compile, other10digests unchanged/not retested. No factory, physical-binding, initializer, sensor, numeric/model/native/replay/audit functions executed. Full source-dataELF-globals/recordingerror-init-worstcapacity/replay independentauditor remain unqualified. Allowncode/config/protocol now actualGit+Release, sourcewitness-report-fullpriorpreimage remoteverified; RAMonly/0newSallocation-cleanupcredit/4MiBprep census bounded; terminal/current/research laterLOCAL no recursive seal. Original120=72closed7whole53valid12technical48unexecuted;SCCR/PRIEST/PSF/PCBF12each;mechanism20=8whole/no gain/new8unexecuted. Monday07stopneworiginal09finish delegationcontinues.\n'
 assert len(text.encode())<=4096
 with H.open('w')as f:f.write(text);f.flush();os.fsync(f.fileno())
 budget();print(json.dumps(dict(passed=True,release_id=release['id'],members=len(rows),joint=joint(),archive_sha256=d.sha(archive),created_unix=time.time())))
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
