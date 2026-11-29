"""Publish the genuine new initializer guard lifetime and missing-data repair."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2280_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2280-full-initializer-guard-lifetime-20261129';PARENT='6d7b17dfea2090bcd1eccb6c253b87e08b0f68cc'
sp=importlib.util.spec_from_file_location('V2280_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=pre['source_upper']
 assert sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in (R/'experiments').iterdir()if p.is_dir()and p.name.startswith('v22'))<=pre['prep_v22_before']+pre['source_upper']<=4194304
def log(value):
 if 'claim'not in value:return
 codes={'stage80':'S','commit80':'C','push80':'P','create80':'R','upload_FULL_INITIALIZER_GUARD_LIFETIME.tar.gz':'A','upload_FULL_INITIALIZER_GUARD_LIFETIME.INDEX.json':'I'}
 code=codes[value['claim']];b=bootstrap();assert code not in b['c'];b['c']+=code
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
 d.call(['git','add','-f','--',*selected()],mutation='stage80');d.call(['git','-c','gc.auto=0','commit','-m','Cover full initializer profile lifetime and provide missing immutable scene dependency'],mutation='commit80')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push80')
 assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
 print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in selected()])))
def finish():
 supplied=json.loads(sys.argv[2]);report=json.loads(supplied['report_raw']);assert supplied['tag']==TAG and supplied['connector_actual404']is True and bootstrap()['c']=='SCP'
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
  if w['path']not in store:add(w['path'],raw)
 add('runs/v2152_weekend_research_program/V2280_FULL_INITIALIZER_GUARD_LIFETIME.json',supplied['report_raw'].encode())
 add('runs/v2152_weekend_research_program/V2280_PRIOR_HANDOFF_PREIMAGE.txt',supplied['prior_preimage'].encode())
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    m=tarfile.TarInfo(row['path']);m.size=row['bytes'];m.mode=0o644;m.mtime=0;tar.addfile(m,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2280_FULL_INITIALIZER_GUARD_LIFETIME_NO_PHYSICAL_ADMISSION',commit=head,parent=PARENT,files=rows,archive=dict(name='FULL_INITIALIZER_GUARD_LIFETIME.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))]);rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 body='Genuine new initializer source repair: same existing profile guard/counters moved before first initializer import and outer try-finally now spans runner exec/main/arena.prepare/provenance through return; guard exceptions become specific BaseException so examined runner except Exception cannot swallow. CPU2/active owner-thread pinned source lease checked before numerical import. All other initializer AST exact after declared guard-lifetime/type/admission erasure. Actual old C2271 KNOWN_FIELD.json missing; new own scene approval root includes byte-identical original arena/SCENE_CASES and original C1067 known-field SHA a2c27394f18509d828790f7550cb4ab8c11393a4440af7777c0e1a4ce6e9d418. Old namespace untouched/unselected. Explicit stdlib source/callback checks only: CPU0 newfactory refuses before numeric import; exact Python detour body not entered and real CPython C sqrt alias denied before argument validation using one literal name substitution, not a MuJoCo API test. Profile error clears hook: only examined fatal unwind supported; all dependency no-swallow/thread/alias/ELF semantics, future recipe/source/namespace and real initializer not qualified.0originalfactory/runner/arena/Source/model/native/replay/auditor/formal48, original120-20-new8 unchanged. New code/data/protocol/report6necessarysource witnesses/fullpriorcheckpoint everyactualGitblob/blockmemberwholeindexSHA. RAMonly/no newSfile/diskarchive/cleanup/newcredit; later terminalCURRENTresearchLOCAL/no recursive seal.'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2280 full initializer guard lifetime and known field dependency','-f','body='+body,'-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create80',timeout=30))
 assets=[]
 for name,raw,ctype in [('FULL_INITIALIZER_GUARD_LIFETIME.tar.gz',archive,'application/gzip'),('FULL_INITIALIZER_GUARD_LIFETIME.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert report['source_erasure_exact']is True and report['old_KNOWN_FIELD_absent']is True and report['new_namespace_selected']is False
 assert report['actual_MuJoCo_API_tested']is False and report['original_factory_runner_arena_called']is False
 assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 final=dict(state='CLOSED_NEW_INITIALIZER_GUARD_LIFETIME_AND_MISSING_DATA_SOURCE_REPAIR',precharge=pre,claims=bootstrap()['c'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(supplied['remote_rows']),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,initializer_AST_exact_after_declared_guard_changes=True,profile_source_scope_before_import_through_arena=True,outer_finally_restore=True,fatal_BaseException_denial=True,old_C2271_known_field_missing=True,new_known_field_SHA256=report['new_KNOWN_FIELD_SHA256'],new_scene_own_approval_root=True,CPU0_factory_refused_before_numeric_import=True,Python_detour_body_not_entered=True,C_builtin_alias_name_fixture_denied=True,profile_error_clears_hook=True,actual_MuJoCo_API_tested=False,new_namespace_selected=False,real_initializer_full_source_qualified=False,limits=report['limits'],Source_model_native_replay_original_auditor_calls=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_retained=True,cleanup_bytes=0,new_credit=0,sized_RAM_transport_no_disk_archive=True,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),next='Fresh actual source/recipe/scene binding and no-swallow/alias/thread/ELF initializer plus whole writer-error-capacity/replay-independent auditor prerequisites remain; no old Source once/codec/NumPy graph retry')
 text='# AUTHORITATIVE V2280 new initializer guard lifetime/data dependency SOURCE REPAIR REMOTE CLOSED; no actual initializer admission\n\n'+json.dumps(final,separators=(',',':'))+'\n\nSame profile guard now source-covers before imports through exec/main/arena/provenance in outerfinally; specific BaseException denies beyond examined runner Exception handlers, CPU2/active source check before import. Old known-field data absent; new scene includes exact immutable KNOWN_FIELD/SCENE_CASES/arena and ownapprovalroot. Source-erasure/stdPython-detour/Cbuiltin-sqrt-name-fixture only; NOactualMuJoCo API/factory/runner/arena/Source/model/native/replay/auditor/formal48. Profile errors clearhook and remaining full dependency/alias/thread/ELF/recipe/Source binding UNQUALIFIED; newscene unselected/oldnamespace untouched.120-20-new8 unchanged. EveryactualGitblob/blockmemberwholeindexSHA verified; RAMonly0newS/diskarchive/cleanup/newcredit/anchorsretained; terminalCURRENTresearchLOCAL/no recursive seal. Monday07neworiginalstop09finish.\n'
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
