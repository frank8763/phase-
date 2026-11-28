"""Bounded existing-index census. No new HTTP, archive hash, credit or deletion."""
import datetime,hashlib,json,os,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[2];P=R/'runs/v2152_weekend_research_program'
def main():
 assert os.sched_getaffinity(0)=={5};out=P/'TRANSPORT_ELIGIBILITY_CENSUS.json';assert not out.exists()
 pre=json.loads((P/'TRANSPORT_ELIGIBILITY_CENSUS_PRECHARGE.json').read_text());assert pre['maximum_inspected_largest_candidates']==8
 proc=subprocess.run(['rg','--files','--hidden','--no-ignore','runs','-g','*.tar.gz','-g','*.tgz','-g','*.part000','-g','!**/rootfs/**','-g','!**/headers/**'],cwd=R,capture_output=True,timeout=30)
 assert proc.returncode in[0,1]and len(proc.stdout)<2097152
 candidates=[]
 for name in proc.stdout.decode().splitlines():
  p=R/name
  if p.is_file()and not p.is_symlink():
   st=p.stat()
   if st.st_size>=1048576:candidates.append((st.st_size,name))
 candidates.sort(reverse=True);rows=[];read_total=0
 for size,name in candidates[:8]:
  path=R/name;indexes=[]
  for directory in [path.parent,path.parent.parent]:
   found=sorted(set(directory.glob('*INDEX*.json'))|set(directory.glob('FINALIZED.json')))
   assert len(found)<=20
   for p in found:
    if p.is_symlink()or not p.is_file()or p.stat().st_size>2097152:continue
    raw=p.read_bytes();read_total+=len(raw);assert read_total<=16777216
    v=json.loads(raw);flags={k:x for k,x in v.items()if type(x)in[bool,type(None)]and any(t in k.lower()for t in ['remote','restore','local','delete'])}
    indexes.append(dict(path=str(p.relative_to(R)),sha256=hashlib.sha256(raw).hexdigest(),flags=flags))
  st=path.lstat();rows.append(dict(path=name,bytes=size,allocated=st.st_blocks*512,device=st.st_dev,inode=st.st_ino,mtime_ns=st.st_mtime_ns,nearest_saved_indexes=indexes,eligible_for_cleanup=False,reason='No complete member/block/whole/index actual-remote proof plus current-input/anchor exclusion was established here; local archive closure is insufficient.'))
 v=dict(created_at=datetime.datetime.now().astimezone().isoformat(),scope='LIMITED_EXISTING_TRANSPORT_METADATA_CENSUS_NOT_CLEANUP_QUALIFICATION',archive_glob_paths=len(proc.stdout.splitlines()),files_at_least1MiB=len(candidates),largest_candidates_inspected=len(rows),index_read_bytes=read_total,rows=rows,eligible_count=0,new_capacity_credit_bytes=0,deleted_bytes=0,HTTP_upload_download_reseal_archive_replay_model_Source=0,all_remaining_candidates_unqualified_or_unknown=True,global_no_other_credit_claim=False,baseline_and_caps_unchanged=True,initial_ignore_enabled_rg_returned0_paths_not_valid_census=True,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
 raw=json.dumps(v,sort_keys=True,separators=(',',':')).encode()+b'\n';assert len(raw)<=12288
 with out.open('xb')as f:f.write(raw)
 print(json.dumps({k:v[k]for k in ['archive_glob_paths','files_at_least1MiB','largest_candidates_inspected','index_read_bytes','new_capacity_credit_bytes','deleted_bytes']}))
if __name__=='__main__':main()
