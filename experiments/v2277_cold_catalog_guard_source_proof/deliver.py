"""Publish the new fixed-source catalog guard dependency and order proof."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2277_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2277-existing-catalog-guard-source-proof-20261129';PARENT='ef86f20a78b3c2fea1156664d3e34b23d9ab77e0'
sp=importlib.util.spec_from_file_location('V2277_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=pre['source_upper']
 assert sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in (R/'experiments').iterdir()if p.is_dir()and p.name.startswith('v22'))<=pre['prep_v22_before']+pre['source_upper']<=4194304
def log(value):
 if 'claim'not in value:return
 codes={'stage77':'S','commit77':'C','push77':'P','create77':'R','upload_COLD_CATALOG_GUARD_SOURCE_PROOF.tar.gz':'A','upload_COLD_CATALOG_GUARD_SOURCE_PROOF.INDEX.json':'I'}
 code=codes[value['claim']];b=bootstrap();assert code not in b['c'];b['c']+=code
 raw=(H.read_text().split(MARK)[0]+MARK+json.dumps(b,separators=(',',':'))+'\n').encode();assert len(raw)<=4096
 with H.open('wb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
d.log=log;d.budget=budget;x.budget=budget;original=d.gh;os.environ['GODEBUG']='http2client=0'
def gh(args,**kw):
 if kw.get('mutation'):return original(args,**kw)
 budget();q=subprocess.run([str(d.GH),*args],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'));assert q.returncode==0 and len(q.stdout)<=2097152;return q.stdout
d.gh=gh
def selected():return sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]+[str(H.relative_to(R))])
def prepare():
 assert not bootstrap()['c'] and not d.call(['git','diff','--cached','--name-only']).strip()
 assert d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
 d.call(['git','add','-f','--',*selected()],mutation='stage77');d.call(['git','-c','gc.auto=0','commit','-m','Prove existing cold catalog size guard and inherited recorder attachment order'],mutation='commit77')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push77')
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
 add('runs/v2152_weekend_research_program/V2277_COLD_CATALOG_GUARD_SOURCE_PROOF.json',supplied['report_raw'].encode())
 add('runs/v2152_weekend_research_program/V2277_PRIOR_HANDOFF_PREIMAGE.txt',supplied['prior_preimage'].encode())
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    m=tarfile.TarInfo(row['path']);m.size=row['bytes'];m.mode=0o644;m.mtime=0;tar.addfile(m,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2277_COLD_CATALOG_GUARD_SOURCE_PROOF_NO_PHYSICAL_ADMISSION',commit=head,parent=PARENT,files=rows,archive=dict(name='COLD_CATALOG_GUARD_SOURCE_PROOF.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))]);rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 body='New fixed-source proof prevents a duplicate catalog wrapper: actual C2271-C2254-C2252-C2251-C2235 inheritance, existing exact typed JSON catalog byte check before attached=True, exception seal/native-step block, recorder-buffer creation then callback-binding base constructor with no native call. Catalog deep-copy/hash-before-every-read and source-only GeometryCatalog.audit checked. None of the examined functions/modules/model APIs is imported or executed. Conditional on exact actual runtime bindings and single-owner setup, this establishes an existing cold catalog admission predicate, NOT an unconditional future bound or complete initializer/error/terminal capacity, source/library/model identity or independent scientific gate. C2276 constructed error counterexample unchanged. No new guard/wrapper or old matrix rerun; no Source/model/native/replay/audit/formal48, original120-20-new8 unchanged. Own new proof/protocol/report and9necessarysource witnesses/fullpriorhandoff actual remote Gitblob/blockmemberwholeindexSHA. RAMonly/no newSfile/diskarchive/cleanup/newcredit; later terminalCURRENTresearch LOCAL/no recursive seal.'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2277 existing cold catalog guard source proof','-f','body='+body,'-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create77',timeout=30))
 assets=[]
 for name,raw,ctype in [('COLD_CATALOG_GUARD_SOURCE_PROOF.tar.gz',archive,'application/gzip'),('COLD_CATALOG_GUARD_SOURCE_PROOF.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert report['source_checks_completed']is True and report['existing_exact_typed_catalog_guard_before_attached']is True and report['formal48_executed']==0
 assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 final=dict(state='CLOSED_EXISTING_COLD_CATALOG_GUARD_SOURCE_PROOF_CONDITIONAL',precharge=pre,claims=bootstrap()['c'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(supplied['remote_rows']),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,existing_guard_source_order_proved=True,guard_order_indices=report['guard_order_indices'],source_inheritance_edges=4,hash_frozen_catalog_source_proved=True,no_duplicate_guard_implemented=True,no_examined_functions_imported_or_executed=True,actual_runtime_class_module_bindings_qualified=False,unconditional_future_catalog_bound_proven=False,complete_initializer_error_terminal_capacity_qualified=False,C2276_constructed_error_counterexample_unchanged=True,remaining=report['remaining'],Source_model_native_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_retained=True,cleanup_bytes=0,new_credit=0,sized_RAM_transport_no_disk_archive=True,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),next='Bind actual runtime/source identity and complete initializer/error/terminal/replay-independent-auditor prerequisites; do not add another catalog wrapper or call this source proof physical admission')
 text='# AUTHORITATIVE V2277 existing cold catalog guard SOURCE PROOF REMOTE CLOSED; conditional, no plant admission\n\n'+json.dumps(final,separators=(',',':'))+'\n\nExisting inherited C2251 exact typed catalog width predicate is before attached=True; failure seals and blocks, frozen buffer hashes checked. Source chain and constructors examined without importing/executing original functions. No duplicate wrapper. This is conditional on actual runtime bindings/single owner, NOT a universal future catalog bound, full initializer/error-terminal/source/library/model identity or scientific gate. C2276 constructed error counterexample unchanged.0Source/model/native/replay/audit/formal48/120-20-new8 unchanged. Necessary code/report/sourcewitnesses/priorhandoff actual Gitblob/blockmemberwholeindex verified; RAMonly0newS/diskarchive/cleanup/newcredit; terminalCURRENTresearchLOCAL/no recursive sealing. Monday07neworiginalstop09finish.\n'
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
