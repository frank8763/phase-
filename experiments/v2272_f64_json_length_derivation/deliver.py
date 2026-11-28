"""Retain conditional finite-float JSON length derivation and primary source evidence, once."""
import fcntl,gzip,importlib.util,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';H=S/'LATEST_HANDOFF.md';MARK='V2272_BOOTSTRAP '
def bootstrap():return next(json.loads(v[len(MARK):])for v in H.read_text().splitlines()if v.startswith(MARK))
pre=bootstrap();TAG='phase-v2272-finite-float-json-bound-20261129';PARENT='ceb31efeef27cee9883a2be958b6f2b42f4f43d6'
sp=importlib.util.spec_from_file_location('V2272_RAM_IO',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d

def joint():return sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in [S,R/'runs/v2181_combined_close_reservation'])
def budget(extra=0):
 assert joint()+extra<=pre['j']<2097152 and time.time()-pre['t']<900
 assert int(subprocess.check_output(['du','-sx','-B1',str(C)]).split()[0])<=131072
 assert sum(int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])for p in (R/'experiments').iterdir()if p.is_dir()and p.name.startswith('v22'))<=pre['prep_v22_before']+pre['source_upper']<=4194304

def log(value):
 if 'claim'not in value:return
 codes={'stage72':'S','commit72':'C','push72':'P','create72':'R','upload_FINITE_FLOAT_JSON_BOUND.tar.gz':'A','upload_FINITE_FLOAT_JSON_BOUND.INDEX.json':'I'};code=codes[value['claim']];b=bootstrap();assert code not in b['c'];b['c']+=code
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
 d.call(['git','add','-f','--',*selected()],mutation='stage72');d.call(['git','-c','gc.auto=0','commit','-m','Derive finite binary64 JSON token bound from pinned upstream formatter contract'],mutation='commit72')
 head=d.call(['git','rev-parse','HEAD']).decode().strip();d.call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='push72')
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
 upstream=supplied['upstream'];assert len(upstream)==6 and sum(len(w['content'].encode())for w in upstream)<=pre['upstream_RAM_upper']
 expected={w['path']:w for w in report['primary_received_source']}
 for item in upstream:
  raw=item['content'].encode();assert d.sha(raw)==expected[item['path']]['received_UTF8_sha256'] and len(raw)==expected[item['path']]['bytes']
  assert item['path'] in {'Modules/_json.c','Objects/floatobject.c','Python/pystrtod.c','Python/dtoa.c','Lib/json/encoder.py','LICENSE'}
  add('runs/v2152_weekend_research_program/V2272_UPSTREAM/cpython-v3.10.20/'+item['path'],raw)
 add('runs/v2152_weekend_research_program/V2272_FINITE_FLOAT_JSON_BOUND.json',json.dumps(report,separators=(',',':')).encode()+b'\n')
 add('runs/v2152_weekend_research_program/V2272_PRIOR_HANDOFF_PREIMAGE.txt',supplied['prior_preimage'].encode())
 b=io.BytesIO()
 with gzip.GzipFile(fileobj=b,mode='wb',mtime=0)as gz:
  with tarfile.open(fileobj=gz,mode='w|')as tar:
   for row in rows:
    member=tarfile.TarInfo(row['path']);member.size=row['bytes'];member.mode=0o644;member.mtime=0;tar.addfile(member,io.BytesIO(store[row['path']]))
 archive=b.getvalue();d.check(archive,rows)
 index=dict(scope='V2272_FINITE_FLOAT_JSON_BOUND_ACTUAL_CADENCE_NEGATIVE',commit=head,parent=PARENT,files=rows,archive=dict(name='FINITE_FLOAT_JSON_BOUND.tar.gz',bytes=len(archive),sha256=d.sha(archive)),blocks=[dict(offset=0,bytes=len(archive),sha256=d.sha(archive))]);rawindex=json.dumps(index,separators=(',',':')).encode()+b'\n'
 release=json.loads(d.gh(['api','--method','POST','repos/'+d.REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase V2272 conditional finite float JSON byte bound','-f','body=Source-conditioned finite binary64 JSON token bound: standard CPython3.10.20 C/Python JSON paths use float repr, shortest DTOA mode0 and17digit roundtrip sufficiency; integer abstract formatting model covers680fixed+21522exponential length cases, maxima23/24ASCII bytes. This is a formatter-contract inference, not exhaustive float testing or formal C/compiler verification. Closed schema bounds1766/1840sensor,132/137command,171indented singleton; original24/4096/256 checks unchanged. Host CPython version/float_info observations do not prove deployed binary/extension or ambient JSON globals match source. Those and errors/initializer/contacts/full capacity/replay-auditor remain UNQUALIFIED. No original sensor/command/saved readout/query/Source/model/numeric/native/replay/audit; formal48 unchanged. Own implementation/protocol/derivation actualGit; six received primary-source texts including PSF LICENSE/dtoa notice retained verbatim as virtualRelease evidence, not installed code. Actual Phase Gitblob and every remote block-member-whole-index SHA, RAMonly0newS allocation-cleanup-credit; terminal laterLOCAL/no recursive seal','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create72',timeout=30))
 assets=[]
 for name,raw,ctype in [('FINITE_FLOAT_JSON_BOUND.tar.gz',archive,'application/gzip'),('FINITE_FLOAT_JSON_BOUND.INDEX.json',rawindex,'application/json')]:
  a,remote=x.upload(release,name,raw,ctype)
  if name.endswith('.tar.gz'):d.check(remote,rows)
  assets.append(dict(name=name,id=a['id'],bytes=len(remote),sha256=d.sha(remote)))
 assert report['source_anchors_passed']is True and report['finite_float_token_upper']==24 and report['deployed_binary_matches_upstream_proven']is False and report['error_chain_strings_initializer_contacts_full_capacity_qualified']is False
 assert d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 final=dict(state='CLOSED_SOURCE_CONDITIONED_F64_JSON_BOUND_NOT_PHYSICAL',precharge=pre,commit=head,parent=PARENT,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=len(supplied['remote_rows']),release_members=len(rows),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=d.sha(archive),index_sha256=d.sha(rawindex),assets=assets,primary_received_source_members=6,primary_source_received_bytes=sum(len(w['content'].encode())for w in upstream),source_formatter_contract_inference=True,abstract_fixed_cases=680,abstract_exponential_cases=21522,maximum_fixed=23,maximum_exponential=24,finite_float_token_upper=24,sensor_compact_default=[1766,1840],command_compact_default_indented=[132,137,171],original_24_4096_256_not_changed=True,deployed_binary_matches_upstream_proven=False,ambient_encoder_global_identity_qualified=False,full_error_init_contacts_capacity_qualified=False,source_model_numeric_native_IOfixture_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_idle=True,all_inputs_anchors_retained=True,cleanup_bytes=0,new_global_credit=0,late_terminal_LOCAL_not_to_reseal=True,created_unix=time.time(),next='Bind real deployed binary and ambient encoders to formatter contract, then complete error/init/contact/all-in recording capacity and original replay-independent-auditor qualification; no vehicle admission from this conditional source proof')
 text='# AUTHORITATIVE V2272 source-conditioned float JSON bound REMOTE CLOSED; no plant admission\n\n'+json.dumps(final,separators=(',',':'))+'\n\nPrimary-source formatter-contract inference only:17digit shortest roundtrip, binary64 exponent range,680fixed/21522exponential abstract length cases ->23fixed/24exponential bytes. Closed sensor1766compact1840default,command132compact137default171indented; old24/4096/256 unchanged. No exhaustive2^64test or proof of C/compiler correctness; host version/float_info not deployed-source-binary or ambient JSON globals qualification. Six received primarysource texts/license in Release only, owncode-protocol-derivation actualGit. No original scan/command/savedreadout/query/Source/numeric/model/native/replay/audit, formal48unexecuted/120-20-new8unchanged. Full errors/init/contacts/capacity/Source/replay independentaudit remain unqualified. All actualPhaseGitblob/blockmemberwholeindexSHA verified, RAMonly/0newSallocation-cleanupcredit/anchorsretained; terminalCURRENTresearchLOCAL/no recursive seal. Monday07stopneworiginal09finish delegationcontinues.\n'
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
