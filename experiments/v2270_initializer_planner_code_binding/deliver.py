"""Retain remaining initializer planner code and checked factory source seam, once."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2270_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2270-initializer-planner-binding-20261129';PARENT='6e851a1611a0ebec2c1ea9e55148cb2ef0ae0bed'
sp=importlib.util.spec_from_file_location('V2270_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d

def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=262144

def log(value):
 if 'claim'not in value:return
 codes={'stage70':'S','commit70':'C','push70':'P','create70':'R','upload_INITIALIZER_PLAN_BINDING.tar.gz':'A','upload_INITIALIZER_PLAN_BINDING.INDEX.json':'I'};code=codes[value['claim']];b=bootstrap();assert code not in b['c'];b['c']+=code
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
 d.call(['git','add','-f','--',*selected()],mutation='stage70');d.call(['git','-c','gc.auto=0','commit','-m','Bind remaining initializer planner FunctionType and exact factory callback'],mutation='commit70')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push70')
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
 add('runs/v2152_weekend_research_program/V2270_INITIALIZER_PLAN_BINDING.json',json.dumps(report,separators=(',',':')).encode()+b'\n')
 add('runs/v2152_weekend_research_program/V2270_PRIOR_HANDOFF_PREIMAGE.txt',supplied['prior_preimage'].encode())
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    member=tarfile.TarInfo(row['path']);member.size=row['bytes'];member.mode=0o644;member.mtime=0;tar.addfile(member,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2270_INITIALIZER_PLAN_BINDING_ACTUAL_CADENCE_NEGATIVE',commit=head,parent=PARENT,files=rows,archive=dict(name='INITIALIZER_PLAN_BINDING.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))]);rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2270 initializer planner FunctionType source binding','-f','body=Remaining original runner line274 initializer planner FunctionType seam: exact original string and regex rewrite AST slice executed on source text, plan compiled but never called; no runner.main or original module/numeric/model/native imports. New factory source adds checked constructor callback injection and one name substitution; erasing these and signature addition gives exact old factory AST. Three NEW seed-specific checked factory modules plus one NEW transformed plan code record, retaining7oldnonfactory records without recompilation; prior3rawfactory records superseded but retained. Active11registry,6compiler calls including slice and original canonical identity. Five compiler/namespace positives and10negatives on explicit software module/function stand-ins; guard not installed, inactive lease cannot construct, CPU0 cannot install. Validate registered code, original source/function, actual module/globals object identity, name/default/closure. Future fresh complete namespace must select new factory alias/11recipe source session and qualified data/ELF/global closure; current owner remains DENY.0Source/initializer/main/plan/numeric/model/physics/replay/audit/formal48. All source/report/prior preimage actually Gitblob and remote block-member-whole-index SHA; RAM only/zero cleanup-credit; terminal laterLOCAL/no recursive seal','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create70',timeout=30))
 assets=[]
 for name,raw,ctype in [('INITIALIZER_PLAN_BINDING.tar.gz',archive,'application/gzip'),('INITIALIZER_PLAN_BINDING.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert report['compiler_and_namespace_checks_passed']is True and len(report['negative'])==10 and len(report['positive'])==5 and report['guard_installed']is False
 assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 final=dict(state='CLOSED_INITIALIZER_PLANNER_CODE_BINDING_NOT_RUNTIME_QUALIFIED',precharge=pre,commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(supplied['remote_rows']),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,factory_AST_after_hook_erasure_exact=True,guard_AST_after_methods_and_count_erasure_exact=True,new_active_recipe_records=4,compiler_calls=6,inherited_nonfactory_not_rebuilt=7,superseded_rawfactory_records_retained=3,active_recipes=11,compiler_namespace_positive=5,compiler_namespace_negative=10,original_string_rewrite_slice_and_regex_lambda_executed=True,actual_runner_main_or_plan_or_initializer_calls=0,guard_installed=False,fresh_factory_alias_and_namespace_selected=False,full_runtime_qualified=False,source_model_numeric_native_IOfixture_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_retained=True,cleanup_bytes=0,new_global_credit=0,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),next='Join new checked factory/11recipes and prior scan frontier in complete fresh source-qualified driver; constructor/data/ELF/global aliases, error/init/fullcapacity/replay-auditor remain independent prerequisites')
 text='# AUTHORITATIVE V2270 initializer planner checked-constructor source REMOTE CLOSED; no plant admission\n\n'+json.dumps(final,separators=(',',':'))+'\n\nExact current runner pure-string/regex slice executed on b69 plan source, compiler only/no main or planner calls. New factory callback and constructor-name substitution erase exactly to original factory AST; new guard methods/count erase exactly to prior guard. Four new active records/6compilecalls/7inheritednonfactory notrebuilt/3supersededrawfactory retained;11active.5positive10negative explicit software namespaces; inactive lease refuses and CPU0 install refuses. No initializer, original module, numeric/model/native/replay/audit executed; guard OFF, future factory alias/namespace/11record Source session not selected, full data/ELF/globals and error/init/worstcapacity/replay independent-audit still unqualified. Source/report/full prior mutable preimage actual remote verified, RAMonly/0cleanupcredit; terminal/current/research laterLOCAL/no recursive seal. Original120=72closed/7whole/53valid/12technical/48unexecuted, SCCR/PRIEST/PSF/PCBF12each;mechanism20=8whole/no gain/new8unexecuted. Monday07stopneworiginal09finish delegationcontinues.\n'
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
