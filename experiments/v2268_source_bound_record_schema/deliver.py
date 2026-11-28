"""Retain actual saved-record cadence negative and typed schema, once."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2268_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2268-source-record-schema-20261129';PARENT='2c1298fd7bcdbfab44dc0611624b16dc55b83d40'
sp=importlib.util.spec_from_file_location('V2268_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d

def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=262144

def log(value):
 if 'claim'not in value:return
 codes={'stage68':'S','commit68':'C','push68':'P','create68':'R','upload_SOURCE_RECORD_SCHEMA.tar.gz':'A','upload_SOURCE_RECORD_SCHEMA.INDEX.json':'I'};code=codes[value['claim']];b=bootstrap();assert code not in b['c'];b['c']+=code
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
 d.call(['git','add','-f','--',*selected()],mutation='stage68');d.call(['git','-c','gc.auto=0','commit','-m','Retain actual sensor cadence counterexample and source-bound record schema'],mutation='commit68')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push68')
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
 for n in ['experiments/v945_rpccr_observation_liveness/physical.py','experiments/v959_hold_response18/physical.py','experiments/v968_rpp_closed_loop_night/physical.py','experiments/v1020_terminal_two_route_development/physical.py','experiments/v1067_causal_replan_brake_reserve/scene_binding.py']:
  add(n,(R/n).read_bytes())
 add('runs/v2152_weekend_research_program/V2268_SOURCE_RECORD_SCHEMA.json',json.dumps(report,separators=(',',':')).encode()+b'\n')
 add('runs/v2152_weekend_research_program/V2268_PRIOR_HANDOFF_PREIMAGE.txt',supplied['prior_preimage'].encode())
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    member=tarfile.TarInfo(row['path']);member.size=row['bytes'];member.mode=0o644;member.mtime=0;tar.addfile(member,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2268_SOURCE_RECORD_SCHEMA_ACTUAL_CADENCE_NEGATIVE',commit=head,parent=PARENT,files=rows,archive=dict(name='SOURCE_RECORD_SCHEMA.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))]);rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2268 source record schema and actual cadence negative','-f','body=Two fixed saved original record schema readouts: individual sensor/command row width checks pass, but strict tick uniqueness and total floor(native/5)+2 fail in BOTH: 43 rows/200 commands and 466/2315; both have three tick0 scans. Factory source explicitly acquires reference/candidate scans before navigation. Preserve negative without changing bound/retrying samples. Actual-prefix pending may already pay constructor scans; combined prospective-growth adequacy remains unknown. Float24-character checked acceptance bound is conditional, not proof all future physical rows satisfy it. No model, Source, native, replay or outcome audit; formal48 unexecuted. Old raw inputs retained and NOT rearchived/deleted. Source witnesses, exact report and prior mutable preimage retained, actual Gitblob and all remote block-member-whole-index SHA. RAM only,0newS allocation/cleanup/credit; late terminal not recursively sealed.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create68',timeout=30))
 assets=[]
 for name,raw,ctype in [('SOURCE_RECORD_SCHEMA.tar.gz',archive,'application/gzip'),('SOURCE_RECORD_SCHEMA.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert report['all_saved_rows_schema_passed']is False and len(report['samples'])==2
 assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 final=dict(state='CLOSED_SOURCE_RECORD_SCHEMA_CADENCE_NEGATIVE',precharge=pre,commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(supplied['remote_rows']),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,all_individual_rows_shape_byte_passed=True,strict_order_and_total_count_passed=False,both_tick0_count=3,samples=[dict(sensor_rows=43,commands=200,unique_ticks=41),dict(sensor_rows=466,commands=2315,unique_ticks=464)],factory_reference_candidate_scans_source=True,normal_sensor4096_command256_unchanged=True,future_capacity_qualified=False,combined_hold_underreservation_proven=False,no_rerun_or_bound_change=True,source_model_numeric_native_IOfixture_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_retained=True,cleanup_bytes=0,new_global_credit=0,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),next='Bind initializer scan lifecycle to actual paid prefix and future scan growth without changing old closed bounds; full source, failed-step error/init/replay-auditor prerequisites still unqualified')
 text='# AUTHORITATIVE V2268 concrete source/record evidence REMOTE CLOSED; no plant admission\n\n'+json.dumps(final,separators=(',',':'))+'\n\nIndividual rows pass conditional typed byte acceptance; both actual saved cohorts REFUTE strict unique sensor ticks and total floor(n/5)+2. Three native0 scans match factory reference/candidate scans plus navigator initial acquisition. No outcome reaudit, no sample replacement, no +3 bound edit, no claim combined hold underreserved: actual pending prefix may pay initialization. Original raw inputs/anchors retained; report/source/prior preimage remotely verified. Current terminal/research laterLOCAL, no recursive seal. Original120=72closed/7whole/53valid/12technical/48unexecuted; SCCR/PRIEST/PSF/PCBF12each; mechanism20=8whole/no proven gain/new8unexecuted. Monday07 stopneworiginal/09 finish; delegation continues.\n'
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
