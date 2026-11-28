"""One bounded new cleanup-candidate discovery; zero unlink or credit."""
import fcntl,gzip,hashlib,json,os,signal,stat,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def raw(path):
 p=R/path;st=p.lstat();assert stat.S_ISREG(st.st_mode)
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  f=os.fstat(fd);assert(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)==(f.st_dev,f.st_ino,f.st_size,f.st_mtime_ns)
  with os.fdopen(os.dup(fd),'rb')as stream:b=stream.read()
  a=os.fstat(fd);assert(f.st_dev,f.st_ino,f.st_size,f.st_mtime_ns)==(a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)
  return b
 finally:os.close(fd)
def identity(p):
 st=p.lstat();assert stat.S_ISREG(st.st_mode);h=hashlib.sha256();fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  f=os.fstat(fd);assert(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_nlink)==(f.st_dev,f.st_ino,f.st_size,f.st_mtime_ns,f.st_nlink)
  with os.fdopen(os.dup(fd),'rb')as stream:
   for b in iter(lambda:stream.read(1048576),b''):h.update(b)
  a=os.fstat(fd);assert(f.st_dev,f.st_ino,f.st_size,f.st_mtime_ns,f.st_nlink)==(a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_nlink)
 finally:os.close(fd)
 return dict(path=str(p.relative_to(R)),bytes=st.st_size,allocated=st.st_blocks*512,sha256=h.hexdigest(),mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino,nlink=st.st_nlink)
def main():
 assert os.sched_getaffinity(0)=={5};started=time.monotonic();old=signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('NEW_CANDIDATE_DISCOVERY_60S_CAP')));signal.alarm(60)
 prepath='runs/v2152_weekend_research_program/HISTORICAL_DUPLICATE_ELIGIBILITY_PRECHARGE.json';pre_raw=raw(prepath);assert sha(pre_raw)=='4826561d93693a02c7babdcccdd6d03f092fc235c503cd8fa489645a40954d88';pre=json.loads(pre_raw);protected=set();source_rows=0;witnesses=[dict(path=prepath,bytes=len(pre_raw),sha256=sha(pre_raw))]
 for name,expected in pre['source_chain_SHA256'].items():
  b=raw(name);assert sha(b)==expected;f=json.loads(b);files=f['files'];assert type(files)is dict;protected.update(files);source_rows+=len(files);witnesses.append(dict(path=name,bytes=len(b),sha256=expected))
 inventory_name='runs/v2181_combined_close_reservation/CLOSED_BAND_INVENTORY.json.gz';b=raw(inventory_name);credit_raw=raw('runs/v2181_combined_close_reservation/CLOSED_BAND_CREDIT.json');assert sha(b)==json.loads(credit_raw)['inventory_sha256'];inv=json.loads(gzip.decompress(b));assert len(inv['rows'])==702
 protected.update(r['path']for r in inv['rows']);witnesses.append(dict(path=inventory_name,bytes=len(b),sha256=sha(b)))
 proof_name='runs/v2152_weekend_research_program/V2226_STORAGE_BARRIER_CHECKPOINT.json';proofraw=raw(proof_name);assert sha(proofraw)=='3981d798135216ad1015e4ece385223733d56507b0d874f698e1e915d127e66b';proof=json.loads(proofraw);assert proof['new_unique_verified_duplicate_credit_bytes']==88276992
 for name in proof['exact_deleted_paths']:
  try:(R/name).lstat()
  except FileNotFoundError:pass
  else:raise AssertionError('PRIOR_CREDIT_PATH_REAPPEARED:'+name)
 witnesses.append(dict(path=proof_name,bytes=len(proofraw),sha256=sha(proofraw)))
 anchors=[]
 for key in ['retained_current_source_anchor','retained_historical_canonical_copy']:
  r=pre[key];actual=identity(R/r['path']);assert actual['sha256']==r['sha256'];anchors.append(actual);protected.add(r['path'])
 assert anchors[0]['sha256']==anchors[1]['sha256']
 roots=['runs/v2176_sccr_common_plant_component','runs/v2180_fresh_projection_component','runs/v2184_fair_raw_controller_math','runs/v2185_raw_command_original_response','runs/v2152_weekend_research_program','runs/v2181_combined_close_reservation',*inv['roots']]
 found=[];archives=[];directories=0;entries=0;links=0;stack=[R/'runs']
 while stack:
  directory=stack.pop();directories+=1
  with os.scandir(directory)as it:
   for e in it:
    entries+=1;assert entries<=500000,'CANDIDATE_WALK_ENTRY_CAP'
    st=e.stat(follow_symlinks=False);p=Path(e.path);name=str(p.relative_to(R))
    if stat.S_ISLNK(st.st_mode):links+=1;continue
    if stat.S_ISDIR(st.st_mode):stack.append(p);continue
    if not stat.S_ISREG(st.st_mode):continue
    if e.name=='WEST_EAST_STATIC_SOURCE.json':
     reasons=[]
     if name in protected:reasons.append('frozen_manifest_or702_or_retained_anchor')
     if any(name==v or name.startswith(v+'/')for v in roots):reasons.append('explicit_current_input_or_inventory_root')
     if st.st_nlink!=1:reasons.append('hardlink_credit_ambiguous')
     row=identity(p);row['protection_reasons']=reasons;row['matches_retained_SHA']=row['sha256']==anchors[0]['sha256']
     row['unqualified_new_potential_duplicate']=not reasons and row['matches_retained_SHA']
     row['deletion_eligible']=False
     if row['unqualified_new_potential_duplicate']:
      near=[];parent=p.parent
      while parent!=R/'runs'and parent.is_relative_to(R/'runs'):
       for child in parent.iterdir():
        stc=child.lstat()
        if stat.S_ISREG(stc.st_mode)and child.suffix=='.json'and any(x in child.name.upper()for x in ['BARRIER','CLOSURE','COMPLETION','RESULT','ARCHIVE_INDEX','CLEANUP','REMOTE']):near.append(str(child.relative_to(R)))
       parent=parent.parent
      row['nearby_proof_paths_not_yet_verified']=sorted(set(near))
     found.append(row)
    elif e.name.endswith(('.tar.gz','.tgz','.tar','.zip')):
     archives.append(dict(path=name,bytes=st.st_size,allocated=st.st_blocks*512,mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino,nlink=st.st_nlink,deletion_eligible=False))
 signal.alarm(0);signal.signal(signal.SIGALRM,old)
 candidates=[r for r in found if r['unqualified_new_potential_duplicate']]
 print(json.dumps(dict(scope='NEW_NONDESTRUCTIVE_DUPLICATE_CANDIDATE_DISCOVERY_NOT_DELETE_OR_CREDIT',complete_walk=True,walk_directories=directories,walk_entries=entries,symlinks_not_followed=links,source_freezes_verified=len(pre['source_chain_SHA256']),logical_source_rows=source_rows,protected_logical_paths=len(protected),retained_anchors=anchors,static_source_files=found,transport_archives=archives,new_unqualified_candidates=len(candidates),new_unqualified_candidate_allocated=sum(r['allocated']for r in candidates),all_candidates_deletion_eligible=False,unknowns=['current-input-anchor completeness beyond inherited manifests','candidate-own closed-round exact evidence','actual representative remote everyblock-member-whole-index readback for new eligibility','all prior credit path reconciliation'],existing_credit_88276992_unchanged=True,new_global_credit=0,deleted_paths=[],original_Source_model_numeric_native_replay_audit=0,formal48_executed=0,input_proofs=witnesses,wall_s=time.monotonic()-started),separators=(',',':')))
if __name__=='__main__':main()
