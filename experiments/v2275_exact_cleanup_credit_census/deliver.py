"""New exact credit census implementation publication; no cleanup or physical authority."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2275_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2275-exact-credit-census-20261129';PARENT='271a2faf18bab0fe9d337767cdbeab99e556434d'
sp=importlib.util.spec_from_file_location('V2275_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=pre['source_upper']
 assert sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in (R/'experiments').iterdir()if p.is_dir()and p.name.startswith('v22'))<=pre['prep_v22_before']+pre['source_upper']<=4194304
def log(value):
 if 'claim'not in value:return
 codes={'stage75':'S','commit75':'C','push75':'P','create75':'R','upload_EXACT_CREDIT_CENSUS.tar.gz':'A','upload_EXACT_CREDIT_CENSUS.INDEX.json':'I'}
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
 d.call(['git','add','-f','--',*selected()],mutation='stage75');d.call(['git','-c','gc.auto=0','commit','-m','Adopt exact already-deleted transport credit in a new source-bound census'],mutation='commit75')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push75')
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
 cert=supplied['certificate_raw'].encode();elig=json.dumps(json.loads(supplied['eligibility_raw']),separators=(',',':')).encode()+b'\n'
 assert d.sha(cert)=='c492efc11d9bf69d3c2e610e0d5de7da43c1f35e30113a493c2aa3b8911d774e'
 assert d.sha(elig)=='03ce1ad00c790c432e6e04930341d3c63de869b9dee8be3fea18e0a13704ee74'
 assert cert.decode().strip()in supplied['prior_preimage']
 add('runs/v2152_weekend_research_program/V2275_EXACT_CREDIT_CENSUS.json',supplied['report_raw'].encode())
 add('runs/v2152_weekend_research_program/V2274_FIXED_POSTDELETE_CERTIFICATE.json',cert)
 add('runs/v2152_weekend_research_program/V2274_FIXED_EXACT_ELIGIBILITY.json',elig)
 add('runs/v2152_weekend_research_program/V2275_PRIOR_HANDOFF_PREIMAGE.txt',supplied['prior_preimage'].encode())
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    m=tarfile.TarInfo(row['path']);m.size=row['bytes'];m.mode=0o644;m.mtime=0;tar.addfile(m,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2275_EXACT_CREDIT_CENSUS_NO_PHYSICAL_ADMISSION',commit=head,parent=PARENT,files=rows,archive=dict(name='EXACT_CREDIT_CENSUS.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))]);rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 body='New exact credit-aware census implementation and explicit unchanged-quota future namespace seam. Consumes immutable raw-byte SHA-bound V2274 actual postdelete certificate and eligibility report, validates original C2226 ledger/barrier/deleted paths, eight retained part/anchor exact SHA-size-allocated-mtime-device-inode-nlink identities. New inherited upper15100170240 is old15143370752 minus unique prior43200512 ONCE before max(actual runs,inherited); no subtraction from already-maximized census, baseline/cap/free-space changes or new credit. Actual readonly census/quota equation check and7negative refusals; no new output root, deletion, original qualifier rerun or old namespace mutation. Full scientific recording/error/init/worstcapacity/Source-data-ELF-globals/replay-independent-audit unqualified, old entry/context DENY intact.0Source/model/native/replay/audit/formal48; original120/20/new8 unchanged. Necessary fixed proof inputs and prior handoff preserved because consumed by new implementation, no reporting-only recursive coverage. All selectedGit actualblob bytes and newRelease block-member-whole-indexSHA verified. RAMonly0transportdisk/cleanup/newcredit; later terminalCURRENTresearch LOCAL/no recursive sealing.'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2275 exact cleanup credit census','-f','body='+body,'-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create75',timeout=30))
 assets=[]
 for name,raw,ctype in [('EXACT_CREDIT_CENSUS.tar.gz',archive,'application/gzip'),('EXACT_CREDIT_CENSUS.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert report['passed']is True and report['new_credit_earned']==0 and report['formal48_executed']==0
 assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 final=dict(state='CLOSED_EXACT_CREDIT_CENSUS_IMPLEMENTED_NOT_PHYSICAL_ADMISSION',precharge=pre,claims=bootstrap()['c'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(supplied['remote_rows']),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,certificate_sha256=d.sha(cert),eligibility_sha256=d.sha(elig),snapshot=report['snapshot'],prior_credit_adopted=43200512,new_credit=0,new_all_prior_evidence_upper=15100170240,negative_refusals=7,old_quota_equations_unchanged=True,new_provider_installed_in_actual_owner=False,full_scientific_recording_and_physical_admission=False,unknowns=report['unknowns'],Source_model_native_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_retained=True,cleanup_bytes=0,sized_RAM_transport_no_disk_archive=True,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),next='Genuine full writer/error/init/worstcapacity or independent static-duplicate eligibility evidence; future Source namespace must explicitly bind new provider with exact frozen raw proofs, old driver DENY unchanged')
 text='# AUTHORITATIVE V2275 exact post-cleanup census REMOTE CLOSED; no plant admission\n\n'+json.dumps(final,separators=(',',':'))+'\n\nOne new provider consumes exact fixed raw proof bytes, validates retainedparts/deletedpaths and all old credit, subtracts prior43200512 only in inherited ledger before max(actual allocation). Actual readonly original quota binding/equations and7negative refusals passed; old code/DENY unchanged. No new deletion/credit/Source/model/native/replay/audit/formal48. Original120/20/new8 unchanged, full scientific gates UNQUALIFIED. Necessary proof inputs/prior handoff remoteverified; current terminal/CURRENT/researchLOCAL/no recursive sealing. Monday07stopneworiginal09finish.\n'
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
