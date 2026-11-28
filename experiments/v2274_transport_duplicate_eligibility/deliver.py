"""Verify and unlink only three exact whole transport duplicates after new publication."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2274_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2274-verified-transport-cleanup-20261129';PARENT='072c33d0aad53f2f6c98834046c082ca3196d000'
sp=importlib.util.spec_from_file_location('V2274_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d

def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=98304
 assert sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in (R/'experiments').iterdir()if p.is_dir()and p.name.startswith('v22'))<=pre['prep_v22_before']+pre['source_upper']<=4194304

def log(value):
 if 'claim'not in value:return
 codes={'stage74':'S','commit74':'C','push74':'P','create74':'R','upload_TRANSPORT_DUPLICATE_ELIGIBILITY.tar.gz':'A','upload_TRANSPORT_DUPLICATE_ELIGIBILITY.INDEX.json':'I','unlink0':'D0','unlink1':'D1','unlink2':'D2'};code=codes[value['claim']];b=bootstrap();assert code not in b['c'];b['c']+=code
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
 d.call(['git','add','-f','--',*selected()],mutation='stage74');d.call(['git','-c','gc.auto=0','commit','-m','Verify actual remote Git archives before exact transport duplicate cleanup'],mutation='commit74')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push74')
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
 for w in report.get('source_witnesses',[]):
  raw=(R/w['path']).read_bytes();assert d.sha(raw)==w['sha256']
  if w['path'] not in store:add(w['path'],raw)
 for row in report['input_proofs']:
  assert d.sha((R/row['path']).read_bytes())==row['sha256'],'DISCOVERY_INPUT_PROOF_CHANGED'
 add('runs/v2152_weekend_research_program/V2274_FIRST_HARNESS_FAILURE.json',json.dumps(supplied['first_failure'],separators=(',',':')).encode()+b'\n')
 add('runs/v2152_weekend_research_program/V2274_NANOSECOND_DIAGNOSIS.json',supplied['diagnosis_raw'].encode())
 add('runs/v2152_weekend_research_program/V2273_ORIGINAL_PYTHON_STDOUT.json',supplied['discovery_raw'].encode())
 add('runs/v2152_weekend_research_program/V2274_TRANSPORT_DUPLICATE_ELIGIBILITY.json',json.dumps(report,separators=(',',':')).encode()+b'\n')
 add('runs/v2152_weekend_research_program/V2274_PRIOR_HANDOFF_PREIMAGE.txt',supplied['prior_preimage'].encode())
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    member=tarfile.TarInfo(row['path']);member.size=row['bytes'];member.mode=0o644;member.mtime=0;tar.addfile(member,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2274_TRANSPORT_DUPLICATE_ELIGIBILITY_ACTUAL_CADENCE_NEGATIVE',commit=head,parent=PARENT,files=rows,archive=dict(name='TRANSPORT_DUPLICATE_ELIGIBILITY.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))]);rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2274 verified whole transport duplicate cleanup','-f','body=New independent cleanup eligibility for exactly3wholetransport archives S1366/1367/1368: actual old-commit Git contents linkage, binary GitblobOID/SHA256/size, index/parts/whole and every547regular member+2exactlinktexts verified; old index restore=false and scientific failures preserved, no old helper/Source/qualifier/push/archive/upload/reseal/scientific audit rerun. Retained .part000 and Git records parts/canonical data remain. Targets untracked/nlink1/excluded56frozenmanifests+702inventory; original702/5linktexts and closedmath identities actually checked, oldcredits paths disjoint and absent. First exactidentity attempt failed because JS rounded nanosecond integers, before remote reads or deletion; preserved44/147/8ns diagnostic and exact original Python stdout. One input-transport correction in SAME900s with unchanged source/candidates/bounds, no thirdattempt; qualifier results/rawdiscovery kept as RAWJSONTEXT and parsed only inPython to preserveint64. This is metadata transport, not another physical record codec. Only AFTER this NEWarchive/index and selectedGit actually remoteverified may helper recheck exactall identities and unlink3precise wholecopies, credit43200512allocatedB once. No static27/raw/contacts/journals/results/source/records parts deleted; no free-space/baseline/cap reset.0modelsSourcephysicsreplay/formal48; full recording scientific gates remain unqualified. RAMonly0newSallocation; later deletion barrierLOCAL/no recursive seal','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create74',timeout=30))
 assets=[]
 for name,raw,ctype in [('TRANSPORT_DUPLICATE_ELIGIBILITY.tar.gz',archive,'application/gzip'),('TRANSPORT_DUPLICATE_ELIGIBILITY.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert report['passed']is True and len(report['candidates'])==3 and report['unique_prospective_allocated_credit']==43200512
 assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 # Exact integer identities are parsed exclusively in Python from raw stdout.
 spec=importlib.util.spec_from_file_location('V2274_exact_identity',C/'qualify.py');q=importlib.util.module_from_spec(spec);spec.loader.exec_module(q)
 keys=['path','bytes','allocated','sha256','mtime_ns','device','inode','nlink']
 for row in report['candidates']:
  assert q.identity(R/row['path'])=={k:row[k]for k in keys}
 for row in report['retained_parts_and_anchors']:assert q.identity(R/row['path'])==row
 for row in report['input_proofs']:assert d.sha((R/row['path']).read_bytes())==row['sha256']
 capraw=(S/'CAPACITY_AFTER_V2226_EXACT_CLEANUP.json').read_bytes();assert d.sha(capraw)=='cc30a634442583cdcb32235a9e51e4a8570adb355af3ae10057aae44e3e07048'
 cap=json.loads(capraw);assert cap['new_all_prior_evidence_upper']==15143370752 and cap['parent_storage_baseline']==14873092096
 deleted=[]
 for i,row in enumerate(report['candidates']):
  budget();assert q.identity(R/row['path'])=={k:row[k]for k in keys}
  d.log(dict(claim='unlink'+str(i)))
  path=R/row['path'];fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
  try:os.unlink(path.name,dir_fd=fd);os.fsync(fd)
  finally:os.close(fd)
  assert not path.exists()and not path.is_symlink();deleted.append(row['path'])
 for row in report['retained_parts_and_anchors']:assert q.identity(R/row['path'])==row
 credit=sum(row['allocated']for row in report['candidates']);assert credit==43200512
 final=dict(state='CLOSED_ACTUAL_REMOTE_VERIFIED_TRANSPORT_DUPLICATES_DELETED',precharge=pre,claims=bootstrap()['c'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(supplied['remote_rows']),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,old_actual_git_part_whole_member_index_verified=True,old_regular_members_verified=547,old_linktexts_verified=2,exact_deleted_paths=deleted,new_unique_credit_bytes=credit,parent_all_prior_evidence_upper=15143370752,new_all_prior_evidence_upper=15100170240,parent_capacity_path='runs/v2152_weekend_research_program/CAPACITY_AFTER_V2226_EXACT_CLEANUP.json',parent_capacity_sha256=d.sha(capraw),original_baseline=14873092096,prospective_root_room_bytes=171290624,all_old_credits_and_caps_unchanged=True,qualified_readout_member='runs/v2152_weekend_research_program/V2274_TRANSPORT_DUPLICATE_ELIGIBILITY.json',qualified_readout_sha256=d.sha(json.dumps(report,separators=(',',':')).encode()+b'\n'),raw_JSON_text_preserved_int64=True,first_harness_failure_preserved=True,first_JS_roundtrip_ns_loss=[44,147,8],one_raw_transport_correction_same900=True,third_attempt_not_done=True,retained_parts_anchors_and_raw_unchanged=True,static27_not_deleted=True,old_proofs_not_modified=True,Source_model_native_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),full_scientific_recording_and_physical_admission=False,next='Only new exact whole-duplicate credit; next conclusive static-duplicate eligibility or full scientific capacity/source/init/error/replay-auditor prerequisites; no codec or old window reopened')
 text='# AUTHORITATIVE V2274 verified transport cleanup CLOSED; no plant admission\n\n'+json.dumps(final,separators=(',',':'))+'\n\nOnly3whole transport duplicates deleted; parts/records/anchors/raw remain. Exact remote oldGit index-parts-whole/547members/2linktexts and NEW publication verified before unlink. New43200512allocatedB credit only; all baseline/caps/prior credits unchanged. First int64 transport failure and rawJSON correction preserved; oldC2273 roundedmtime not deletion evidence.27static copies retained.0Source/model/native/replay/audit/formal48;120/20/new8unchanged. Full scientific gates unqualified. TerminalLOCAL/no recursive seal; Monday07neworiginalstop09finish.\n'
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
