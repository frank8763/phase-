"""Publish the new exception-capacity counterexample and exact-size preflight."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2276_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2276-exception-capacity-counterexample-20261129';PARENT='de8de191497541a5f60d6e0e948fdc28f602cf04'
sp=importlib.util.spec_from_file_location('V2276_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=pre['source_upper']
 assert sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in (R/'experiments').iterdir()if p.is_dir()and p.name.startswith('v22'))<=pre['prep_v22_before']+pre['source_upper']<=4194304
def log(value):
 if 'claim'not in value:return
 codes={'stage76':'S','commit76':'C','push76':'P','create76':'R','upload_EXCEPTION_CAPACITY_COUNTEREXAMPLE.tar.gz':'A','upload_EXCEPTION_CAPACITY_COUNTEREXAMPLE.INDEX.json':'I'}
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
 d.call(['git','add','-f','--',*selected()],mutation='stage76');d.call(['git','-c','gc.auto=0','commit','-m','Expose an arbitrary exception text capacity counterexample with exact size preflight'],mutation='commit76')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push76')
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
 add('runs/v2152_weekend_research_program/V2276_EXCEPTION_CAPACITY_COUNTEREXAMPLE.json',supplied['report_raw'].encode())
 add('runs/v2152_weekend_research_program/V2276_PRIOR_HANDOFF_PREIMAGE.txt',supplied['prior_preimage'].encode())
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    m=tarfile.TarInfo(row['path']);m.size=row['bytes'];m.mode=0o644;m.mtime=0;tar.addfile(m,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2276_EXCEPTION_CAPACITY_COUNTEREXAMPLE_NO_PHYSICAL_ADMISSION',commit=head,parent=PARENT,files=rows,archive=dict(name='EXCEPTION_CAPACITY_COUNTEREXAMPLE.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))]);rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 body='One constructed software counterexample to the unqualified arbitrary exception-text envelope, not an observed vehicle failure. Exact original Python plan gives metadata56455888/reservation57511936; standard ValueError with56455889 ASCII x characters retained by original exception_chain yields56456312 typed metadata bytes,424 over the COMPLETE metadata cap. Original PlannedFailureSink.emit actually refuses COMPLETE_EXCEPTION_METADATA_TOO_WIDE before any I/O; no constructor/state/NumPy/model. New same-format exact-size stream preflight matches original serialization byte count and refuses before write, no truncation/replacement/codec/cap change; not installed and does not establish a future reachable-error bound. Fixed witness generator and SHA retained, large witness RAMonly/no disk artifact. Whole failure capacity, original source/init/replay-independent-audit still unqualified;0formal48/120-20-new8 unchanged. New own code/protocol/report/sourcewitnesses/fullpriorhandoff actual Git/Release everyblockmemberwholeindexSHA; no old qualifier/helper/remote archive reseal rerun, no new cleanupcredit. Late terminalCURRENTresearch LOCAL/no recursive seal.'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2276 exception text capacity counterexample','-f','body='+body,'-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create76',timeout=30))
 assets=[]
 for name,raw,ctype in [('EXCEPTION_CAPACITY_COUNTEREXAMPLE.tar.gz',archive,'application/gzip'),('EXCEPTION_CAPACITY_COUNTEREXAMPLE.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert report['completed']is True and report['whole_failure_capacity_qualified']is False and report['formal48_executed']==0
 assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 final=dict(state='CLOSED_CONSTRUCTED_EXCEPTION_CAPACITY_COUNTEREXAMPLE_NOT_VEHICLE_FAILURE',precharge=pre,claims=bootstrap()['c'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(supplied['remote_rows']),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,witness_definition=report['witness_definition'],metadata_upper=report['plan']['metadata_upper'],original_encoded_metadata_bytes=report['exact_original_encoded_metadata_bytes'],excess_bytes=report['excess_bytes'],metadata_SHA256=report['metadata_sha256'],original_emit_refusal=report['original_emit_refusal'],original_emit_no_IO_reached=True,exact_stream_preflight_matches_original=True,new_preflight_installed_in_original_driver=False,whole_failure_capacity_qualified=False,no_text_truncated_or_replaced=True,normal_codec_and_all_caps_unchanged=True,observed_vehicle_failure=False,Source_model_native_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_retained=True,cleanup_bytes=0,new_credit=0,sized_RAM_transport_no_disk_archive=True,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),next=report['next'])
 text='# AUTHORITATIVE V2276 arbitrary exception capacity COUNTEREXAMPLE REMOTE CLOSED; constructed software input, no vehicle failure\n\n'+json.dumps(final,separators=(',',':'))+'\n\nOne fixed standard ValueError source-component counterexample: exact original typed metadata56456312B exceeds full planned56455888B by424; actual original emit refused before I/O. This does not show the message occurs in original plant. New exact stream size preflight matches original bytes; no truncation/replacement/cap/codec change, NOTinstalled, future error/catalog/terminal capacity still UNQUALIFIED. Witness RAMonly, definition+SHA/report preserved; no disk cleanup/newcredit/Source/model/native/replay/audit/formal48. Original120/20/new8 unchanged. Every actual Gitblob/block/member/whole/index verified; terminalCURRENTresearchLOCAL/no recursive sealing. Monday07neworiginalstop09finish.\n'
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
