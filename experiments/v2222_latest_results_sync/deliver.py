"""Human-requested latest code/results backup, real remote byte verification."""
import datetime,fcntl,gzip,hashlib,io,json,os,subprocess,tarfile,time
from pathlib import Path

R=Path(__file__).resolve().parents[2]
P=R/'runs/v2152_weekend_research_program'
S=R/'runs/v2222_latest_results_sync'
GH=R/'tools/phase_storage_20261107/vendor/gh'
TAG='phase-v2222-latest-results-20261128'
REPO='frank8763/phase-'
J=P/'V2222_SYNC_OPERATIONS.jsonl'
CLOSE=P/'V2222_SYNC_REMOTE_CLOSURE.json'
INDEX=P/'V2222_SYNC_INDEX.json.gz'
TOOL=hashlib.sha256(GH.read_bytes()).hexdigest()
START=time.monotonic()
sha=lambda raw:hashlib.sha256(raw).hexdigest()


def du(path):
 return int(subprocess.check_output(['du','-sx','-B1',str(path)],timeout=20).split()[0]) if path.exists() else 0


def budget(extra=0):
 pre=json.loads((P/'LATEST_RESULTS_SYNC_PRECHARGE.json').read_bytes())
 assert du(P)+du(R/'runs/v2181_combined_close_reservation')+extra<=pre['joint_before']+65536<=2097152
 assert du(S)<=2097152+8192
 assert time.monotonic()-START<900


def put(path,value):
 raw=json.dumps(value,separators=(',',':'),allow_nan=False).encode()+b'\n'
 budget(((len(raw)+4095)//4096)*4096)
 with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())


def log(value):
 raw=json.dumps(dict(unix=time.time(),**value),separators=(',',':')).encode()+b'\n'
 assert (J.stat().st_size if J.exists() else 0)+len(raw)<=8192
 budget(4096)
 with J.open('ab') as f:f.write(raw);f.flush();os.fsync(f.fileno())


def call(args,*,input=None,timeout=60,mutation=None,cap=16777216):
 budget()
 if mutation:log(dict(event='claim',operation=mutation))
 try:
  value=subprocess.run(args,cwd=R,input=input,capture_output=True,timeout=timeout,env=dict(os.environ,GODEBUG='http2client=0'))
 except BaseException as e:
  if mutation:log(dict(event='unknown',operation=mutation,error=repr(e)))
  raise
 assert len(value.stdout)<=cap and len(value.stderr)<=65536
 if mutation:log(dict(event='return',operation=mutation,rc=value.returncode,stdout_sha256=sha(value.stdout),stderr_sha256=sha(value.stderr)))
 assert value.returncode==0,'COMMAND_FAILED:'+value.stderr.decode(errors='replace')[-250:]
 return value.stdout


def gh(args,**kw):
 assert sha(GH.read_bytes())==TOOL
 return call([str(GH),*args],**kw)


def verify_archive(raw,rows):
 wanted={x['path']:x for x in rows};seen=set()
 with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
  for item in t:
   assert item.isfile() and item.name in wanted and item.name not in seen
   seen.add(item.name);data=t.extractfile(item).read();r=wanted[item.name]
   assert len(data)==item.size==r['bytes'] and sha(data)==r['sha256']
 assert seen==set(wanted)


def execute():
 assert os.sched_getaffinity(0)=={5} and not S.exists() and not J.exists() and not CLOSE.exists() and not INDEX.exists()
 assert sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 assert not call(['git','diff','--cached','--name-only']).strip(),'PREEXISTING_STAGED_CHANGES'
 parent=call(['git','rev-parse','HEAD']).decode().strip()
 assert parent=='d6dae405ab559a79540609d16ff169ae2f24b961'
 old=json.loads((P/'V2212_SELECTED_REPORTING.INDEX.json').read_bytes());oldpaths={x['path'] for x in old['files']}
 names=set()
 for folder in (R/'experiments').iterdir():
  if folder.is_dir() and folder.name.startswith('v') and folder.name[1:5].isdigit() and 2186<=int(folder.name[1:5])<=2222:
   names.update(str(p.relative_to(R)) for p in folder.rglob('*') if p.is_file() and p.suffix in {'.py','.md','.cpp','.json'} and '__pycache__' not in p.parts)
 names.update(x['path'] for x in old['files'] if x['path'].startswith('docs/'))
 late=json.loads((P/'FINITE_BRANCH_LATE_LOCAL_INDEX.json').read_bytes())
 names.update(x['path'] for x in late['files'] if x['path'].startswith('docs/'))
 names.update(call(['git','diff','--name-only','--','docs']).decode().splitlines())
 names.add('docs/paper_ras/working_20261126/FIXED_SIGNED_TURN_GEOMETRY_V2218_20261128.md')
 names.update(str(p.relative_to(R)) for p in P.iterdir() if p.is_file() and p.suffix in {'.json','.jsonl','.md'} and str(p.relative_to(R)) not in oldpaths and not p.name.startswith('V2222_'))
 names.update(['CURRENT_EXPERIMENT.json','RESEARCH_STATUS.md'])
 store={};rows=[]
 for name in sorted(names):
  p=R/name;assert p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(R)
  raw=p.read_bytes();raw.decode('utf-8');assert len(raw)<=2097152
  store[name]=raw;rows.append(dict(path=name,bytes=len(raw),sha256=sha(raw)))
 assert sum(len(x) for x in store.values())<=8*1048576
 # Freeze selected files in Git; no scientific Source qualification is claimed.
 call(['git','add','-f','--',*[x['path'] for x in rows]],mutation='stage_selected_reporting')
 call(['git','-c','gc.auto=0','commit','-m','Sync latest Phase diagnostics and incomplete multi-algorithm status'],mutation='commit_selected_reporting')
 head=call(['git','rev-parse','HEAD']).decode().strip()
 call(['git','push','origin','HEAD:refs/heads/main'],timeout=30,mutation='unique_reporting_push')
 ref=call(['git','ls-remote','origin','refs/heads/main'],timeout=5).decode().split()[0]
 assert ref==head
 # Actual remote Blob bytes, not a local object/ref-only proxy.
 git_verified=0
 for start in range(0,len(rows),40):
  batch=rows[start:start+40]
  fields=' '.join('b'+str(i)+':object(expression:'+json.dumps(head+':'+r['path'])+'){... on Blob{text byteSize oid}}' for i,r in enumerate(batch))
  query='query { repository(owner:"frank8763",name:"phase-") {'+fields+'} }'
  answer=json.loads(gh(['api','graphql','--input','-'],input=json.dumps(dict(query=query)).encode()))
  assert not answer.get('errors'), 'REMOTE_BLOB_GRAPHQL_ERROR'
  for i,row in enumerate(batch):
   blob=answer['data']['repository']['b'+str(i)]
   assert blob and blob['text'] is not None
   data=blob['text'].encode('utf-8')
   assert len(data)==blob['byteSize']==row['bytes'] and sha(data)==row['sha256']
   row['actual_remote_git_blob_oid']=blob['oid'];git_verified+=1
 # Archive saved-result bytes at the exact selected commit, without old-scope reseal.
 buffer=io.BytesIO()
 with gzip.GzipFile(fileobj=buffer,mode='wb',mtime=0) as gz:
  with tarfile.open(fileobj=gz,mode='w|') as t:
   for row in rows:
    item=tarfile.TarInfo(row['path']);item.size=row['bytes'];item.mtime=0;item.mode=0o644;t.addfile(item,io.BytesIO(store[row['path']]))
 raw=buffer.getvalue();verify_archive(raw,rows)
 index=dict(scope='LATEST_SELECTED_REPORTING_NOT_SCIENTIFIC_SOURCE_OR_FULL_RUNTIME',tag=TAG,commit=head,parent=parent,files=rows,archive=dict(name='LATEST_RESULTS.tar.gz',bytes=len(raw),sha256=sha(raw)),blocks=[dict(offset=0,bytes=len(raw),sha256=sha(raw))],actual_remote_git_blob_readback_members=git_verified,all_closed_source_scopes_unchanged=True,complete_runtime_restoration=False,navigation_or_mechanism_gain=False)
 indexraw=json.dumps(index,separators=(',',':')).encode()+b'\n';assert len(raw)+len(indexraw)<=2097152
 packed=gzip.compress(indexraw,mtime=0);assert len(packed)<=49152
 budget(((len(packed)+4095)//4096)*4096+16384)
 with INDEX.open('xb') as f:f.write(packed)
 S.mkdir();archive=S/'LATEST_RESULTS.tar.gz';idx=S/'LATEST_RESULTS.INDEX.json'
 archive.write_bytes(raw);idx.write_bytes(indexraw)
 identities={}
 for p in [archive,idx]:
  st=p.stat();identities[p.name]=dict(bytes=st.st_size,mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino,sha256=sha(p.read_bytes()))
 log(dict(event='frozen_transport',commit=head,members=len(rows),archive_bytes=len(raw),index_sha256=sha(indexraw)))
 # One read-only tag lookup; require a definite404 before mutation.
 lookup=subprocess.run([str(GH),'api','repos/'+REPO+'/releases/tags/'+TAG],cwd=R,capture_output=True,timeout=30)
 assert lookup.returncode!=0 and b'404' in lookup.stderr,'TAG_NOT_CONFIRMED_ABSENT'
 release=json.loads(gh(['api','--method','POST','repos/'+REPO+'/releases','-f','tag_name='+TAG,'-f','target_commitish='+head,'-f','name=Phase latest diagnostics and unfinished multi-algorithm evidence','-f','body=Selected code, saved results and status through V2221. Formal common group remains72closed/7whole/53valid/12technical/48unexecuted. No new navigation or mechanism benefit. This is not full scientific runtime restoration.','-F','draft=false','-F','prerelease=false','-f','make_latest=false'],mutation='create_new_reporting_release',timeout=30))
 for p in [archive,idx]:gh(['release','upload',TAG,str(p),'--repo',REPO],mutation='upload_'+p.name)
 assets=json.loads(gh(['api','repos/'+REPO+'/releases/'+str(release['id'])+'/assets?per_page=100']))
 byname={x['name']:x for x in assets}
 remote=[]
 for p,expected in [(archive,raw),(idx,indexraw)]:
  asset=byname[p.name];assert asset['size']==len(expected)
  data=gh(['api','-H','Accept: application/octet-stream','repos/'+REPO+'/releases/assets/'+str(asset['id'])])
  assert len(data)==len(expected) and sha(data)==sha(expected)
  if p==archive:verify_archive(data,rows)
  remote.append(dict(name=p.name,asset_id=asset['id'],bytes=len(data),sha256=sha(data)))
 assert all(sha((R/r['path']).read_bytes())==r['sha256'] for r in rows),'INPUT_CHANGED_NO_CLEANUP'
 freed=0
 for p in [archive,idx]:
  st=p.stat();actual=dict(bytes=st.st_size,mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino,sha256=sha(p.read_bytes()))
  assert actual==identities[p.name]
  freed+=st.st_blocks*512;p.unlink()
 assert sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 proof=dict(passed=True,scope=index['scope'],commit=head,parent=parent,remote_ref_exact=True,actual_remote_git_blob_members=git_verified,release_url=release['html_url'],release_id=release['id'],members=len(rows),archive_bytes=len(raw),archive_sha256=sha(raw),index_sha256=sha(indexraw),compressed_index_path=str(INDEX.relative_to(R)),compressed_index_sha256=sha(packed),actual_remote_block_member_whole_index_SHA=True,assets=remote,exact_transport_cleanup=identities,transport_allocated_bytes_removed=freed,no_scientific_raw_inputs_sources_or_anchors_deleted=True,no_new_global_capacity_credit=True,installed_IO_tool_sha256=TOOL,models_Source_physics_replay_audit=0,late_closure_not_in_this_archive=True,REVIEW_exact=True,both_locks_held=True,created_unix=time.time())
 put(CLOSE,proof)
 print(json.dumps(dict(passed=True,commit=head,members=len(rows),release_url=release['html_url'],transport_removed_bytes=freed)))


if __name__=='__main__':
 handles=[]
 try:
  for name in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
   f=(R/name).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);handles.append(f)
  execute()
 except BaseException as error:
  if not CLOSE.exists():put(CLOSE,dict(passed=False,first_error=repr(error),unknown_mutations_must_be_read_only_reconciled=True,no_blind_retry=True))
  print(json.dumps(dict(passed=False,first_error=repr(error))));raise SystemExit(1)
 finally:
  for f in handles:f.close()
