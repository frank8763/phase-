"""Read-only actual Gitblob/archive recovery for new transport eligibility."""
import base64,fcntl,gzip,hashlib,importlib.util,io,json,os,stat,subprocess,sys,tarfile,time,urllib.parse
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('V2274_IO_ONLY',R/'experiments/v2224_typed_virtual_history/deliver.py');x=importlib.util.module_from_spec(sp);sp.loader.exec_module(x);d=x.d
TARGETS=[('runs/v1366_canonical_timed_lattice','records/canonical_shared_controllers_v1366_20261119'),('runs/v1367_shared_recovery_component','records/shared_recovery_component_v1367_20261119'),('runs/v1368_rolling_map_entry','records/rolling_map_entry_v1368_20261119')]
sha=lambda raw:hashlib.sha256(raw).hexdigest()
def identity(p):
 p=Path(p);st=p.lstat();assert stat.S_ISREG(st.st_mode)
 for q in p.parents:
  if q==R.parent:break
  assert not q.is_symlink()
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW);h=hashlib.sha256()
 try:
  z=os.fstat(fd);assert(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_nlink)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_nlink)
  with os.fdopen(os.dup(fd),'rb')as f:
   for b in iter(lambda:f.read(1048576),b''):h.update(b)
  a=os.fstat(fd);assert(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_nlink)==(a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_nlink)
 finally:os.close(fd)
 return dict(path=str(p.relative_to(R)),bytes=st.st_size,allocated=st.st_blocks*512,sha256=h.hexdigest(),mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino,nlink=st.st_nlink)
def main():
 assert os.sched_getaffinity(0)=={5};started=time.monotonic();pre=next(json.loads(v.split(' ',1)[1])for v in(S/'LATEST_HANDOFF.md').read_text().splitlines()if v.startswith('V2274_BOOTSTRAP '));discovery=json.loads(sys.argv[1]);assert discovery['complete_walk']and discovery['new_global_credit']==0
 def budget():assert time.time()-pre['t']<900
 requests=[]
 def get(endpoint):
  budget();assert sha(d.GH.read_bytes())==d.TOOL
  p=subprocess.run([str(d.GH),'api',endpoint],cwd=R,capture_output=True,timeout=45,env=dict(os.environ,GODEBUG='http2client=0'))
  assert p.returncode==0,('READONLY_GIT_REQUEST_FAILED',endpoint,p.returncode,sha(p.stderr))
  assert len(p.stdout)<=64*1048576
  value=json.loads(p.stdout);requests.append(dict(endpoint=endpoint,response_bytes=len(p.stdout),response_sha256=sha(p.stdout)));return value
 def blob(head,name):
  endpoint='repos/'+d.REPO+'/contents/'+urllib.parse.quote(name,safe='/')+'?ref='+head
  meta=get(endpoint);oid=subprocess.check_output(['git','rev-parse',head+':'+name],cwd=R).decode().strip()
  assert meta['type']=='file'and meta['sha']==oid
  value=get('repos/'+d.REPO+'/git/blobs/'+oid);assert value['sha']==oid and value['encoding']=='base64'
  raw=base64.b64decode(value['content']);assert len(raw)==value['size']==meta['size']
  assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==oid
  return raw,oid
 inherited=json.loads((S/'HISTORICAL_DUPLICATE_ELIGIBILITY_PRECHARGE.json').read_bytes());protected=set();input_proofs=[]
 for name,expected in inherited['source_chain_SHA256'].items():
  raw=(R/name).read_bytes();assert sha(raw)==expected;protected.update(json.loads(raw)['files']);input_proofs.append(dict(path=name,sha256=expected))
 invp=R/'runs/v2181_combined_close_reservation/CLOSED_BAND_INVENTORY.json.gz';invraw=invp.read_bytes();inv=json.loads(gzip.decompress(invraw));assert len(inv['rows'])==702;protected.update(v['path']for v in inv['rows'])
 for name in ['runs/v2145_verified_whole_transport_recovery/RESULT.json','runs/v2152_weekend_research_program/V2226_STORAGE_BARRIER_CHECKPOINT.json']:
  raw=(R/name).read_bytes();v=json.loads(raw);paths=[r['path']for r in v['removed']]if 'removed'in v else v['exact_deleted_paths']
  assert all(not (R/n).exists()and not(R/n).is_symlink()for n in paths)
  protected.update(paths);input_proofs.append(dict(path=name,sha256=sha(raw)))
 from experiments.v2242_current_census_binding.census import verify_inventory
 inventory_proof=verify_inventory()
 candidates=[];retained=[];groups=[]
 old={v['path']:v for v in discovery['transport_archives']}
 for root,record in TARGETS:
  budget();p=R/root/'archive/evidence.tar.gz';row=identity(p);prior=old[row['path']]
  assert all(row[k]==prior[k]for k in ['bytes','allocated','mtime_ns','device','inode','nlink'])and row['nlink']==1
  assert row['path']not in protected
  assert subprocess.run(['git','ls-files','--error-unmatch','--',row['path']],cwd=R,capture_output=True).returncode!=0
  result_path=R/root/'SYNC_RESULT.json';synraw=result_path.read_bytes();sync=json.loads(synraw);assert sync['remote_verified']is True and sync['raw_deleted']is False;head=sync['head']
  index_path=R/root/'ARCHIVE_INDEX.json';local_index=index_path.read_bytes();index=json.loads(local_index);assert index['archive_sha256']==row['sha256']and index['archive_bytes']==row['bytes']
  assert index['remote_download_restore_verified']is False  # Preserve this old incomplete claim.
  remote_index,index_oid=blob(head,record+'/ARCHIVE_INDEX.json');assert remote_index==local_index
  parts=[];part_rows=[]
  for part in index['parts']:
   assert part['bytes']<=33554432
   original=identity(R/root/'archive'/part['name']);recorded=identity(R/record/part['name']);assert original['sha256']==recorded['sha256']==part['sha256']and original['bytes']==recorded['bytes']==part['bytes']
   got,oid=blob(head,record+'/'+part['name']);assert len(got)==part['bytes']and sha(got)==part['sha256'];parts.append(got)
   retained.extend([original,recorded]);part_rows.append(dict(name=part['name'],bytes=len(got),sha256=sha(got),actual_remote_git_blob_oid=oid))
  archive=b''.join(parts);del parts
  assert len(archive)==index['archive_bytes']and sha(archive)==index['archive_sha256']
  wanted={v['path']:v for v in index['files']};seen=set();regular=links=0
  with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz')as t:
   for member in t:
    assert member.name in wanted and member.name not in seen;expected=wanted[member.name]
    if 'symlink'in expected:assert member.issym()and member.linkname==expected['symlink'];links+=1
    else:
     assert member.isfile()and member.size==expected['bytes'];h=hashlib.sha256()
     stream=t.extractfile(member)
     for b in iter(lambda:stream.read(1048576),b''):h.update(b)
     assert h.hexdigest()==expected['sha256'];regular+=1
    seen.add(member.name)
  assert seen==set(wanted);del archive
  row.update(restore_commit=head,restore_record_directory=record,restore_parts=part_rows,restore_index_path=str(index_path.relative_to(R)),restore_index_sha256=sha(remote_index),restore_index_git_blob_oid=index_oid,producer_sync_path=str(result_path.relative_to(R)),producer_sync_sha256=sha(synraw),no_old_index_flag_changed=True)
  candidates.append(row);groups.append(dict(root=root,old_commit=head,actual_remote_Git_contents_tree_and_blob_verified=True,actual_part_whole_member_index_SHA=True,regular_members=regular,exact_symlink_texts=links,links_not_followed=True,old_local_index_restore_flag=False,eligibility_only_not_scientific_reaudit=True))
  input_proofs.extend([dict(path=str(index_path.relative_to(R)),sha256=sha(local_index)),dict(path=str(result_path.relative_to(R)),sha256=sha(synraw))])
 for a in discovery['retained_anchors']:
  assert identity(R/a['path'])==a;retained.append(a)
 assert len(candidates)==3 and sum(r['allocated']for r in candidates)==43200512
 print(json.dumps(dict(scope='NEW_THREE_TRANSPORT_DUPLICATE_ELIGIBILITY_ACTUAL_GIT_READBACK',passed=True,candidates=candidates,retained_parts_and_anchors=retained,groups=groups,actual_remote_requests=requests,inventory_proof=inventory_proof,input_proofs=input_proofs,all_targets_outside_frozen_source_and_original702=True,unique_prospective_allocated_credit=43200512,static27_not_selected_or_deleted=True,deletion_or_credit_before_new_publication=0,original_baseline=14873092096,parent_all_prior_upper=15143370752,all_prior_credits_preserved=True,old_index_or_sync_or_release_not_modified=True,old_scientific_scope_not_requalified=True,original_Source_model_numeric_native_replay_audit=0,formal48_executed=0,wall_s=time.monotonic()-started),separators=(',',':')))
if __name__=='__main__':
 fs=[]
 try:
  for name in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
   f=(R/name).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);fs.append(f)
  main()
 except BaseException as error:print(json.dumps(dict(passed=False,first_error=repr(error),delete_credit=0,no_blind_retry=True)));raise SystemExit(1)
 finally:
  for f in fs:f.close()
