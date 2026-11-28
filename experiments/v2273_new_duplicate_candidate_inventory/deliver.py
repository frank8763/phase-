"""Retain new non-destructive duplicate candidate inventory, no deletion or credit."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2273_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2273-new-duplicate-candidates-20261129';PARENT='aa52f3624e89fbcfde35d1583d37202878334067'
sp=importlib.util.spec_from_file_location('V2273_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d

def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=98304
 assert sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in (R/'experiments').iterdir()if p.is_dir()and p.name.startswith('v22'))<=pre['prep_v22_before']+pre['source_upper']<=4194304

def log(value):
 if 'claim'not in value:return
 codes={'stage73':'S','commit73':'C','push73':'P','create73':'R','upload_NEW_DUPLICATE_CANDIDATES.tar.gz':'A','upload_NEW_DUPLICATE_CANDIDATES.INDEX.json':'I'};code=codes[value['claim']];b=bootstrap();assert code not in b['c'];b['c']+=code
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
 d.call(['git','add','-f','--',*selected()],mutation='stage73');d.call(['git','-c','gc.auto=0','commit','-m','Discover new cleanup candidates without deleting inputs or counting credit'],mutation='commit73')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push73')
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
 for row in report['input_proofs']:
  assert d.sha((R/row['path']).read_bytes())==row['sha256'],'DISCOVERY_INPUT_PROOF_CHANGED'
 add('runs/v2152_weekend_research_program/V2273_NEW_DUPLICATE_CANDIDATES.json',json.dumps(report,separators=(',',':')).encode()+b'\n')
 add('runs/v2152_weekend_research_program/V2273_PRIOR_HANDOFF_PREIMAGE.txt',supplied['prior_preimage'].encode())
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    member=tarfile.TarInfo(row['path']);member.size=row['bytes'];member.mode=0o644;member.mtime=0;tar.addfile(member,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2273_NEW_DUPLICATE_CANDIDATES_ACTUAL_CADENCE_NEGATIVE',commit=head,parent=PARENT,files=rows,archive=dict(name='NEW_DUPLICATE_CANDIDATES.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))]);rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2273 new duplicate candidate discovery only','-f','body=One new bounded no-follow runs inventory:245380entries/54644directories,52remaining static source copies and25transport archives;27potential new same-SHA static data duplicates totaling397246464allocatedB are outside the inherited56freeze union/original702 paths and explicit protected roots. These are UNQUALIFIED candidates, NOT deletion eligibility or available capacity. Current-input-anchor completeness beyond inherited manifests, own closed-round evidence, exact actual representative remote block-member-whole-index verification and all prior credit path reconciliation still required. Every candidate remains protected/no unlink/no credit; original baseline and C2226 credit88276992 unchanged. Exact retained S1089+S1643 canonical copies and prior deleted-path absence checked. All original trajectories/contacts/journals/results and current inputs retained. No model/Source/solver/replay/scientific audit or old helper/qualification/reseal rerun; formal48 unchanged. Own new code/protocol/readout and full prior handoff actualGit/Release, all actual Phase Gitblob/block-member-whole-indexSHA; old raw/source-freeze inputs only SHA pointers, not rearchived. RAMonly0newS allocation-cleanup-credit; terminal laterLOCAL/no recursive seal','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create73',timeout=30))
 assets=[]
 for name,raw,ctype in [('NEW_DUPLICATE_CANDIDATES.tar.gz',archive,'application/gzip'),('NEW_DUPLICATE_CANDIDATES.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert report['complete_walk']is True and report['new_unqualified_candidates']==27 and report['all_candidates_deletion_eligible']is False and report['deleted_paths']==[] and report['new_global_credit']==0
 assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 final=dict(state='CLOSED_NEW_DUPLICATE_CANDIDATES_UNQUALIFIED_NO_DELETE',precharge=pre,commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(supplied['remote_rows']),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,complete_no_follow_inventory=True,walk_entries=245380,walk_directories=54644,remaining_static_source_files=52,transport_archives=25,new_unqualified_candidates=27,new_unqualified_candidate_allocated=397246464,source_freezes_verified=56,original702_paths_protected=True,all_candidates_deletion_eligible=False,deleted_paths=[],new_global_credit=0,prior_C2226_credit_88276992_unchanged=True,unknowns=report['unknowns'],source_model_numeric_native_IOfixture_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_retained=True,cleanup_bytes=0,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),next='Conclusive independent eligibility checks on discovered static-data duplicates only: actual current-input-anchor exclusion, candidate-own closed proofs, representative actual remote restoration and all credit reconciliation BEFORE any delete; no new capacity admitted from discovery')
 text='# AUTHORITATIVE V2273 new duplicate candidate DISCOVERY REMOTE CLOSED; no deletion, no credit, no plant admission\n\n'+json.dumps(final,separators=(',',':'))+'\n\nOne fresh bounded no-follow inventory found27potential same-SHA staticdata copies/397246464allocatedB,52remaining staticcopies and25archives. They are UNQUALIFIED, all retained and NOT deletion eligible.56immutable Source manifests+original702 path protection+two retained canonicalanchors+six prior credited paths absent checked; inherited-manifest absence alone does not establish complete current-input-anchor exclusion. Candidate-own closed proofs, actual representative remote restore/blockmemberwholeindex and all prior-credit reconciliation remain. No old helper/Source/qualifier/scientific replay-audit/reseal rerun; no rawtrajectory/contact/journal/result/source/input/anchor modified or deleted. C2226credit88276992 and all baseline/caps unchanged; discovered bytes not charged as available space. New code/protocol/exact readout/priorpreimage remoteverified, old inputs SHA pointers only; RAMonly0newSallocation-cleanupcredit/terminalCURRENTresearchLOCAL/no recursive seal.0Source/model/numeric/native/replay/audit/formal48;12072closed7whole53valid12technical48unexecuted/20=8whole no gain/new8unexecuted. Monday07stopneworiginal09finish delegationcontinues.\n'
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
