"""Publish the new dormant independent auditor join and live descriptor checks."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2279_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2279-joined-independent-auditor-binding-20261129';PARENT='93bc9f5dd74780a344b175a7f090b7a31a4f92e1'
sp=importlib.util.spec_from_file_location('V2279_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=pre['source_upper']
 assert sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in (R/'experiments').iterdir()if p.is_dir()and p.name.startswith('v22'))<=pre['prep_v22_before']+pre['source_upper']<=4194304
def log(value):
 if 'claim'not in value:return
 codes={'stage79':'S','commit79':'C','push79':'P','create79':'R','upload_JOINED_INDEPENDENT_AUDITOR_BINDING.tar.gz':'A','upload_JOINED_INDEPENDENT_AUDITOR_BINDING.INDEX.json':'I'}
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
 d.call(['git','add','-f','--',*selected()],mutation='stage79');d.call(['git','-c','gc.auto=0','commit','-m','Join independent full-state bytes to original auditor behind source and lock ownership'],mutation='commit79')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push79')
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
 add('runs/v2152_weekend_research_program/V2279_JOINED_INDEPENDENT_AUDITOR_BINDING.json',supplied['report_raw'].encode())
 add('runs/v2152_weekend_research_program/V2279_PRIOR_HANDOFF_PREIMAGE.txt',supplied['prior_preimage'].encode())
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    m=tarfile.TarInfo(row['path']);m.size=row['bytes'];m.mode=0o644;m.mtime=0;tar.addfile(m,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2279_JOINED_INDEPENDENT_AUDITOR_BINDING_NO_PHYSICAL_ADMISSION',commit=head,parent=PARENT,files=rows,archive=dict(name='JOINED_INDEPENDENT_AUDITOR_BINDING.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))]);rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 body='New dormant adapter joins independent stdlib full-state byte validation to unchanged original C2271 scientific auditor with distinct roles. Requires CPU2, exact supplied live original lock open descriptions, active same-owner-thread source guard and sourcepins, complete actual-recorded-replay counts, safe same-root input SHA/identities before-after. New cold16384byte original quota hold must be created before first grant/model and included in unchanged task/root worst capacity; bounded4096B proof written via original quota callback then explicit file+directory fsync and actual raw readback/SHA before old fullauditor call. Plain original atomic fallback was not assumed fsync, actual saved byte order used for SHA. Original audit convention/file untouched, returned pointer links separate proof. CPU5 real lock-FD verification and4missing/reversed/duplicate/closed negatives; CPU0 actual adapter refuses before context import. Full body/Source/model/native/replay/original auditor/C2278 saved case NOTexecuted, adapter not selected, all scientific gates unqualified/formal48 unchanged. New code/protocol/report8necessarysource witnesses/fullpriorhandoff actual everyGitblob/blockmemberwholeindexSHA. RAMonly/no newSfile/diskarchive/cleanup/newcredit; later terminalCURRENTresearchLOCAL/no recursive sealing.'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2279 joined independent auditor binding','-f','body='+body,'-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create79',timeout=30))
 assets=[]
 for name,raw,ctype in [('JOINED_INDEPENDENT_AUDITOR_BINDING.tar.gz',archive,'application/gzip'),('JOINED_INDEPENDENT_AUDITOR_BINDING.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert len(report['negative_refusals'])==4 and report['cpu0_guard']['cpu0_adapter_refused_before_context_import']is True
 assert report['full_body_executed']is False and report['actual_byte_audit_cases']==report['original_auditor_calls']==0
 assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 final=dict(state='CLOSED_DORMANT_JOINED_INDEPENDENT_AUDITOR_SOURCE_AND_DESCRIPTOR_BINDING',precharge=pre,claims=bootstrap()['c'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(supplied['remote_rows']),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,live_original_lock_descriptor_identity_checked=True,descriptor_negative_refusals=4,cpu0_adapter_refused_before_context_import=True,new_cold_hold_bytes=16384,new_proof_cap_bytes=4096,new_proof_file_directory_fsync_and_actual_byte_SHA_implemented=True,old_quota_caps_and_original_auditor_convention_unchanged=True,adapter_installed_in_driver=False,full_body_executed=False,Source_model_native_replay_original_auditor_calls=0,new_saved_byte_audit_cases=0,C2278_saved_case_not_repeated=True,full_scientific_auditor_qualified=False,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_retained=True,cleanup_bytes=0,new_credit=0,sized_RAM_transport_no_disk_archive=True,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),next='Fresh genuinely source-qualified driver must wire cold16KiB reservation/save callback/live lockFDs and account full writer-init-error capacity before selecting adapter; no source gate created by this code')
 text='# AUTHORITATIVE V2279 dormant joined independent auditor binding REMOTE CLOSED; no full auditor/plant admission\n\n'+json.dumps(final,separators=(',',':'))+'\n\nNew adapter enforces CPU2/original live lockFDs/active source guard/exact input SHA-identity, independent bytes before unchanged fullauditor; separate cold16KiB hold and <=4KiB proof with explicit file-directory fsync/actual saved SHA. Real descriptor guard4negatives and CPU0 precontext refusal only. Fullbody/Source/model/native/replay/originalauditor/savedcase NOTexecuted; unselected, scientific gates UNQUALIFIED.0new savedcase/formal48; original120/20/new8 unchanged, C2278once not repeated. All actual Gitblob/blockmemberwholeindexSHA verified; RAMonly0newS/diskarchive/cleanup/newcredit; inputsanchors retained/terminalCURRENTresearchLOCAL/no recursive seal. Monday07neworiginalstop09finish.\n'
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
