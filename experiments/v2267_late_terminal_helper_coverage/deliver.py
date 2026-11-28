"""Cover only late IO helper and exact prior recovered checkpoint, once."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2267_BOOTSTRAP '
HELPER='experiments/v2266_driver_exec_guard_join/recover_terminal.py'
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2267-late-terminal-helper-coverage-20261129';PARENT='40d9837d9277bca2bb3cef74bd14757dc5ed4e9e'
sp=importlib.util.spec_from_file_location('V2267_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d

def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=262144

def log(value):
 if 'claim'not in value:return
 codes={'stage67':'S','commit67':'C','push67':'P','create67':'R','upload_LATE_TERMINAL_HELPER.tar.gz':'A','upload_LATE_TERMINAL_HELPER.INDEX.json':'I'};code=codes[value['claim']];b=bootstrap();assert code not in b['c'];b['c']+=code
 raw=(H.read_text().split(MARK)[0]+MARK+json.dumps(b,separators=(',',':'))+'\n').encode();assert len(raw)<=4096
 with H.open('wb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
d.log=log;d.budget=budget;x.budget=budget;original=d.gh;os.environ['GODEBUG']='http2client=0'
def gh(args,**kw):
 if kw.get('mutation'):return original(args,**kw)
 budget();q=subprocess.run([str(d.GH),*args],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'));assert q.returncode==0 and len(q.stdout)<=2097152;return q.stdout
d.gh=gh

def selected():return sorted([str(p.relative_to(R))for p in C.iterdir()if p.suffix in {'.py','.md'}]+[HELPER,str(H.relative_to(R))])
def prior():return next(json.loads(v)for v in H.read_text().splitlines()if v.startswith('{'))
def prepare():
 p=prior();assert p['state']=='CLOSED_SOURCE_JOIN_REMOTE_RECOVERED_LATE_HELPER_LOCAL'and p['no_second_push_ref_create_archive_upload']is True
 assert d.sha((R/HELPER).read_bytes())==p['late_repair_helper_sha256']and not bootstrap()['c']
 assert not d.call(['git','diff','--cached','--name-only']).strip()and d.call(['git','rev-parse','HEAD']).decode().strip()==PARENT
 d.call(['git','add','-f','--',*selected()],mutation='stage67');d.call(['git','-c','gc.auto=0','commit','-m','Retain late readonly terminal recovery helper without resealing source artifacts'],mutation='commit67')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push67')
 assert d.call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]==head
 print(json.dumps(dict(commit=head,tag=TAG,members=[dict(path=n,oid=d.call(['git','rev-parse',head+':'+n]).decode().strip())for n in selected()])))
def finish():
 supplied=json.loads(sys.argv[2]);assert supplied['tag']==TAG and supplied['connector_actual404']is True and bootstrap()['c']=='SCP'
 head=d.call(['git','rev-parse','HEAD']).decode().strip();assert supplied['commit']==head and d.call(['git','rev-parse','HEAD^']).decode().strip()==PARENT
 assert set(selected())=={r['path']for r in supplied['remote_rows']};rows=[];store={}
 for row in supplied['remote_rows']:
  raw=d.call(['git','show',head+':'+row['path']]);assert raw==row['content'].encode()and row['oid']==d.call(['git','rev-parse',head+':'+row['path']]).decode().strip();store[row['path']]=raw;rows.append(dict(path=row['path'],bytes=len(raw),sha256=d.sha(raw),actual_remote_git_blob_oid=row['oid']))
 old=prior();assert d.sha(store[HELPER])==old['late_repair_helper_sha256']
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    member=tarfile.TarInfo(row['path']);member.size=row['bytes'];member.mode=0o644;member.mtime=0;tar.addfile(member,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2267_LATE_HELPER_ONLY_NO_OLD_ARTIFACT_RESEAL',commit=head,parent=PARENT,files=rows,archive=dict(name='LATE_TERMINAL_HELPER.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))])
 rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2267 late readonly terminal helper retention','-f','body=Only late V2266 recover_terminal.py, this new pureIO coverage helper/protocol and necessary prior recovered checkpoint/precharge. No old77member artifact rearchive/reseal, old Source/query/qualifier/test/push/upload/deliver rerun. Existing V2266 source artifacts actually verified before first terminal KeyError; readonly original-window recovery fixed nested-input terminal lookup and preserved first error, without a second mutation. Exact late helper bytes now actual newGit and independentRelease member SHA; no claim earlier Git/Release contained them. RAMonly actual everyremote block/member/whole/index and Gitblob bytes,0newS allocation/no cleanup-credit. This scope does not archive its later terminal proof; no recursive coverage loop.0Source/numeric/model/native/replay/audit/formal48, original120/20/new8 unchanged, scientific source/driver gates unqualified.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create67',timeout=30))
 assets=[]
 for name,raw,ctype in [('LATE_TERMINAL_HELPER.tar.gz',archive,'application/gzip'),('LATE_TERMINAL_HELPER.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert d.sha((R/HELPER).read_bytes())==old['late_repair_helper_sha256']and d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 final=dict(state='CLOSED_LATE_IO_HELPER_REMOTE_COVERED',precharge=dict(created_unix=pre['t'],joint_before=pre['j'],maximum_added_allocated=0,prep_source_upper=262144,maximum_scope_seconds=900),claims=bootstrap()['c'],commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(rows),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,late_helper=HELPER,late_helper_sha256=old['late_repair_helper_sha256'],late_helper_covered_in_newGit_and_Release=True,prior_V2266_release_id=old['release_id'],prior_V2266_archive_sha256=old['archive_sha256'],prior_V2266_first_terminal_error=old['first_terminal_error'],prior_recovered_checkpoint_preimage_in_actual_remote_Git_Release=True,no_old_source_test_query_qualifier_push_archive_upload_deliver_repeated=True,guard_lifetime_source_join_implemented=True,guard_installed=False,full_runtime_qualified=False,source_model_numeric_native_IO_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_retained=True,cleanup_bytes=0,new_global_credit=0,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),next='Return to scientific prerequisite implementation: actual constructor/global FunctionType/data/ELF closure, full recording worst capacity/error/initializer/original replay-independent-auditor before any fresh original plant; no more reporting-only seals')
 text='# AUTHORITATIVE V2267 late IO helper coverage REMOTE CLOSED; V2266 source join preserved, no runtime admission\n\n'+json.dumps(final,separators=(',',':'))+'\n\nCanonical V2267_CHECKPOINT is this sameblock terminal. V2266 source join52compiled43unchanged/driver-entry-context-history ASTerasures exact/namespace audit compiler only; original driver/context/peer DENY retained. The archive was already remotely verified when late terminal KeyError occurred; original-window readonly repair preserved the failure and rechecked nested input SHA without second mutation. Late pureIO helper now covered by this distinct4-member Git/Release, not the old77member bundle. Prior full recovered checkpoint is in this snapshot; current terminal/CURRENT/research remain laterLOCAL and MUST NOT trigger another seal.0Source/model/numeric/native/IO/replay/audit/formal48; original120=72closed7whole53valid12technical48unexecuted(SCCR/PRIEST/PSF/PCBF12each), mechanism20=8whole/no gain/new8unexecuted. Full scientific driver/source/capacity/error/init/replay-audit gates remain; MondayNov30stopneworiginal07/finish09 delegation continues.\n'
 assert len(text.encode())<=4096
 with H.open('w')as f:f.write(text);f.flush();os.fsync(f.fileno())
 budget();print(json.dumps(dict(passed=True,release_id=release['id'],members=len(rows),joint=joint(),late_helper_remote_covered=True)))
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
