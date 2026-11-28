"""Publish the independent saved-state byte auditor and its one actual saved case."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2278_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2278-independent-saved-state-byte-auditor-20261129';PARENT='eda3dd4f45fdd4f3b0c14b490c49857d23f14179'
sp=importlib.util.spec_from_file_location('V2278_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=pre['source_upper']
 assert sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in (R/'experiments').iterdir()if p.is_dir()and p.name.startswith('v22'))<=pre['prep_v22_before']+pre['source_upper']<=4194304
def log(value):
 if 'claim'not in value:return
 codes={'stage78':'S','commit78':'C','push78':'P','create78':'R','upload_INDEPENDENT_SAVED_STATE_BYTE_AUDITOR.tar.gz':'A','upload_INDEPENDENT_SAVED_STATE_BYTE_AUDITOR.INDEX.json':'I'}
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
 d.call(['git','add','-f','--',*selected()],mutation='stage78');d.call(['git','-c','gc.auto=0','commit','-m','Add independent stdlib full-state byte auditor and verify one original saved record'],mutation='commit78')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push78')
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
 # Raw report text is parsed only in Python, preserving nanosecond int64.
 from experiments.v2278_independent_saved_state_byte_auditor.reader import file_digest,identity
 for row in report['input_proofs']:
  actual=file_digest(R/row['path']);assert all(actual[k]==v for k,v in row.items()),'SAVED_INPUT_CHANGED'
 binding=json.loads(supplied['bindingproof_raw'])
 assert binding['reusable_auditor_loop_AST_exact_tested_case']is True
 assert d.sha((C/'check.py').read_bytes())==binding['tested_check_source_sha256']
 assert d.sha((C/'audit.py').read_bytes())==binding['reusable_auditor_source_sha256']
 add('runs/v2152_weekend_research_program/V2278_LIBRARY_AST_EQUIVALENCE.json',supplied['bindingproof_raw'].encode())
 add('runs/v2152_weekend_research_program/V2278_INDEPENDENT_SAVED_STATE_BYTE_AUDITOR.json',supplied['report_raw'].encode())
 add('runs/v2152_weekend_research_program/V2278_PRIOR_HANDOFF_PREIMAGE.txt',supplied['prior_preimage'].encode())
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    m=tarfile.TarInfo(row['path']);m.size=row['bytes'];m.mode=0o644;m.mtime=0;tar.addfile(m,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2278_INDEPENDENT_SAVED_STATE_BYTE_AUDITOR_NO_PHYSICAL_ADMISSION',commit=head,parent=PARENT,files=rows,archive=dict(name='INDEPENDENT_SAVED_STATE_BYTE_AUDITOR.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))]);rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 body='New independent stdlib ZIP/NPY full-state byte auditor, one fixed actual original S1639 record under CPU2 and both original locks, nice19/thread1/no NumPy/MuJoCo/producer decoder/original auditor. Exact initial464bytes plus all44750 recorded rows of qpos/qvel/ctrl/mocap_pos/mocap_quat/time:20764000native-state bytes match bit-for-bit between FULL_STATE_NPLUS1 tail and NATIVE_TRACE. Original44750actual/44750replay remain OLD recorded counts, not new integrations/replay or requalified scientific result. One-bit control mutation in RAM and missing Nplus1 initial row both refused. New reusable audit_records loop AST-identical to executed one-case loop, compiled but not rerun; source proof preserved. New saved-byte audit cases1, no full scientific independent-auditor or Source/model/replay/geometry-causal-policy/controller/error-init capacity qualification/formal48. Large protected original inputs exact SHA-size-mtime-device-inode bound and rechecked, not rearchived/deleted. Actual new Gitblob/Release everyblockmemberwholeindexSHA includes new code/protocol/raw report/fullpriorhandoff/ASTbinding proof; RAMonly/no disktransport/newSfile/cleanup/newcredit. Late terminalCURRENTresearchLOCAL/no recursive seal.'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2278 independent saved-state byte auditor','-f','body='+body,'-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create78',timeout=30))
 assets=[]
 for name,raw,ctype in [('INDEPENDENT_SAVED_STATE_BYTE_AUDITOR.tar.gz',archive,'application/gzip'),('INDEPENDENT_SAVED_STATE_BYTE_AUDITOR.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert report['saved_byte_consistency_passed']is True and report['saved_byte_audit_cases']==1 and report['formal48_executed']==0
 assert report['compared_native_state_bytes']==20764000 and report['initial_state_bytes']==464
 assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 owner=report['owned_saved_auditor_identity'];proc=Path('/proc')/str(owner['pid'])
 assert not proc.exists()or proc.joinpath('stat').read_text().rsplit(')',1)[1].split()[19]!=owner['start_ticks'],'SAVED_AUDITOR_STILL_RUNNING'
 final=dict(state='CLOSED_NEW_INDEPENDENT_SAVED_BYTE_AUDITOR_ONE_OLD_ACTUAL_CASE',precharge=pre,claims=bootstrap()['c'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(supplied['remote_rows']),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,new_saved_byte_audit_cases=1,old_original_saved_case='S1639_pilot_WE_full',old_native_rows_checked=44750,old_recorded_replay_rows=44750,new_native=0,new_replay=0,initial_state_bytes=464,all_six_fields_native_bytes=20764000,all_state_bytes_bitwise_equal=True,negative_refusals=2,reusable_loop_AST_exact=True,reusable_entry_not_executed=True,original_case_audit_not_repeated=True,original_auditor_calls=0,full_future_independent_auditor_qualified=False,old_scientific_result_not_requalified=True,input_proof_rows=len(report['input_proofs']),input_proof_readout_member='runs/v2152_weekend_research_program/V2278_INDEPENDENT_SAVED_STATE_BYTE_AUDITOR.json',input_proof_readout_sha256=d.sha(supplied['report_raw'].encode()),owned_saved_auditor_identity=owner,Source_model_calls=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_retained=True,cleanup_bytes=0,new_credit=0,sized_RAM_transport_no_disk_archive=True,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),next='Integrate independent saved-byte validation only within genuinely qualified future full auditor/source context; initializer/error wholecapacity and Source/full replay-independent scientific auditor remain unqualified')
 text='# AUTHORITATIVE V2278 independent saved-state byte auditor REMOTE CLOSED; one OLD actual record, no new physics\n\n'+json.dumps(final,separators=(',',':'))+'\n\nNew stdlib-only independent byte auditor checked initial464B and20,764,000state bytes/all44750 OLD original S1639 rows, six fields bit-for-bit equal;2derivedRAM negatives refused. Exact reusable loop AST proven/compiled without second saved-case execution. This is saved consistency, NOT new numerical replay/geometry-contact-causal-policy/controller audit or old scientific requalification.1new saved-byte audit case;0Source/model/newnative/newreplay/originalauditor/formal48;120-20-new8 unchanged. Original inputs/anchors retained with exact SHA-identity, not rearchived/deleted. All actual Gitblob/blockmemberwholeindexSHA verified; RAMonly0newS/diskarchive/cleanup/newcredit; terminalCURRENTresearchLOCAL/no recursive seal. Monday07neworiginalstop09finish.\n'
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
