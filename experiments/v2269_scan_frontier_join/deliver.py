"""Retain new scan frontier source and actual driver hooks, once."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2269_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2269-scan-frontier-join-20261129';PARENT='c44fde4aa66a3c11843ce2bbc192a69f5145618d'
sp=importlib.util.spec_from_file_location('V2269_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d

def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=262144

def log(value):
 if 'claim'not in value:return
 codes={'stage69':'S','commit69':'C','push69':'P','create69':'R','upload_SCAN_FRONTIER_JOIN.tar.gz':'A','upload_SCAN_FRONTIER_JOIN.INDEX.json':'I'};code=codes[value['claim']];b=bootstrap();assert code not in b['c'];b['c']+=code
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
 d.call(['git','add','-f','--',*selected()],mutation='stage69');d.call(['git','-c','gc.auto=0','commit','-m','Bind constructor scan prefix and future accepted scan frontier'],mutation='commit69')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push69')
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
 add('runs/v2152_weekend_research_program/V2269_SCAN_FRONTIER_JOIN.json',json.dumps(report,separators=(',',':')).encode()+b'\n')
 add('runs/v2152_weekend_research_program/V2269_PRIOR_HANDOFF_PREIMAGE.txt',supplied['prior_preimage'].encode())
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    member=tarfile.TarInfo(row['path']);member.size=row['bytes'];member.mode=0o644;member.mtime=0;tar.addfile(member,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2269_SCAN_FRONTIER_JOIN_ACTUAL_CADENCE_NEGATIVE',commit=head,parent=PARENT,files=rows,archive=dict(name='SCAN_FRONTIER_JOIN.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))]);rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2269 scan frontier and capture driver source join','-f','body=Actual new driver-binding source installs ScanFrontier before existing actual-prefix capture, checks frontier before native and closes at sealing; four edit erasure gives exact parent AST. Three constructor t0 packets adopted without callbacks; later one accepted original scan per increasing multiple-of5 tick requires one stored packet, equal returned packet, typed byte bounds and byte-exact unchanged canonical state/counts. Refusals poison later native guards; no callback on invalid scheduling. One CPU0 explicit software stand-in matrix:4 accepted live scans/18 negatives, no original scan/model/numeric/native/capture/combined/replay/audit methods executed. This accepted-event invariant is NOT future physical capacity or scientific Source permission. V2268 total-count counterexample remains unchanged; no sample replay/rerun, no bound change. Old gates/namespace remain DENY; new source is a future integration seam. Source witnesses/report/prior full handoff retained with actual Gitblob and block-member-whole-index SHA; RAM only/zero cleanup-credit. Formal48 and120/20/new8 unchanged; terminal laterLOCAL/no recursive seal','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create69',timeout=30))
 assets=[]
 for name,raw,ctype in [('SCAN_FRONTIER_JOIN.tar.gz',archive,'application/gzip'),('SCAN_FRONTIER_JOIN.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert report['source_hook_erasure_AST_exact']is True and len(report['negative'])==18 and report['guard_installed_in_original_owner']is False
 assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 final=dict(state='CLOSED_SCAN_FRONTIER_DRIVER_SOURCE_JOIN_NOT_PHYSICAL',precharge=pre,commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(supplied['remote_rows']),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,source_hook_erasure_AST_exact=True,stand_in_adopted_constructor_rows=3,stand_in_adoption_callbacks=0,stand_in_live_scans=4,stand_in_negative=18,new_guard_installed_in_original_owner=False,normal_sensor4096_command256_unchanged=True,future_capacity_qualified=False,total_floor_n5_plus2_not_repaired_or_claimed=True,no_original_saved_scan_readout_or_source_query_rerun=True,source_model_numeric_native_IOfixture_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_retained=True,cleanup_bytes=0,new_global_credit=0,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),next='Bind new scan frontier hooks in complete future qualified namespace, prove exceptional/error/initializer capacity and source closure/replay-auditor; no original launch from stand-in event checks')
 text='# AUTHORITATIVE V2269 scan frontier/capture driver source join REMOTE CLOSED; no plant admission\n\n'+json.dumps(final,separators=(',',':'))+'\n\nNew source adopts all constructor sensor rows without acquisition, installs original scan wrapper before actual capture, verifies typed packet/append cardinality and canonical state unchanged, poisons scan faults, checks before native and closes at seal. Four-source-edit erasure yields exact C2266 driver binding AST. Explicit software stand-ins only:3constructor rows/0adoption callbacks/4live scans/18negative. No original sensor, model, numeric, native, capture, combined, replay or audit method executed. V2268 failed strict total-count predicate remains; no +3 fix or saved input rerun. Actual-prefix constructor cost is paid by existing capture; future accepted-event invariant alone does not qualify physical worst capacity. Old namespace and source admission DENY remain. Source/report/priorpreimage actual remote verified, RAMonly/0cleanup-credit, current terminalLOCAL/no recursive seal. Original120=72closed/7whole/53valid/12technical/48unexecuted;SCCR/PRIEST/PSF/PCBF12each;mechanism20=8whole/no gain/new8unexecuted. Monday07neworiginalstop/09finish delegationcontinues.\n'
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
