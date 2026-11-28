"""Disjoint remainder of existing archives; existing metadata only, no cleanup."""
import datetime,hashlib,json,os,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[2];P=R/'runs/v2152_weekend_research_program'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def main():
 assert os.sched_getaffinity(0)=={5};out=P/'REMAINING_TRANSPORT_METADATA.json';assert not out.exists()
 priorpath=P/'TRANSPORT_ELIGIBILITY_CENSUS.json';prior=json.loads(priorpath.read_bytes());excluded={r['path']for r in prior['rows']};assert len(excluded)==8
 pre=json.loads((P/'REMAINING_TRANSPORT_PRECHARGE.json').read_text());assert pre['maximum_metadata_read']==33554432
 p=subprocess.run(['rg','--files','--hidden','--no-ignore','runs','-g','*.tar.gz','-g','*.tgz','-g','*.part000','-g','!**/rootfs/**','-g','!**/headers/**'],cwd=R,capture_output=True,timeout=30);assert p.returncode in[0,1]and len(p.stdout)<2097152
 candidates=[]
 for name in p.stdout.decode().splitlines():
  f=R/name
  if name not in excluded and f.is_file()and not f.is_symlink()and f.stat().st_size>=1048576:candidates.append(name)
 assert len(candidates)==54,'CENSUS_POPULATION_CHANGED_REPLAN_BEFORE_READING'
 proofs={};rows=[];read_total=0;errors=[]
 for name in sorted(candidates):
  path=R/name;refs=[];directories={path.parent,path.parent.parent,path.parent.parent/'cloud'}
  for directory in sorted(directories):
   if not directory.is_dir()or directory.is_symlink():continue
   files=sorted(p for p in directory.glob('*.json')if any(t in p.name.lower()for t in ['index','remote','delivery','verify','verifi','finalized','manifest']))
   assert len(files)<=64,'EXCESSIVE_METADATA_DISCOVERY'
   for f in files:
    if not f.is_file()or f.is_symlink():continue
    key=str(f.relative_to(R));refs.append(key)
    if key in proofs:continue
    st=f.stat()
    if st.st_size>2097152:proofs[key]=dict(status='SKIPPED_OVERSIZE_NOT_ABSENT');continue
    raw=f.read_bytes();read_total+=len(raw);assert read_total<=33554432
    try:
     v=json.loads(raw);flags={k:x for k,x in v.items()if type(x)in[bool,type(None)]and any(t in k.lower()for t in ['remote','restore','local','delete','upload','download'])}if type(v)is dict else{}
     positive=any(x is True and ('remote'in k.lower()or'restore'in k.lower())and not any(t in k.lower()for t in ['pending','not_','missing'])for k,x in flags.items())
     proofs[key]=dict(sha256=sha(raw),bytes=len(raw),flags=flags,remote_or_restore_positive_flag=positive)
    except (ValueError,TypeError)as e:proofs[key]=dict(status='UNREADABLE_JSON_NOT_ABSENT',sha256=sha(raw));errors.append(dict(path=key,error=repr(e)))
  st=path.lstat();rows.append(dict(path=name,bytes=st.st_size,allocated=st.st_blocks*512,device=st.st_dev,inode=st.st_ino,mtime_ns=st.st_mtime_ns,metadata_refs=sorted(set(refs)),cleanup_authorized=False))
 positive=[r['path']for r in rows if any(proofs[k].get('remote_or_restore_positive_flag')for k in r['metadata_refs'])]
 v=dict(created_at=datetime.datetime.now().astimezone().isoformat(),scope='DISJOINT54_REMAINING_LARGE_ARCHIVES_EXISTING_METADATA_ONLY',prior_census_sha256=sha(priorpath.read_bytes()),excluded_prior_candidates=sorted(excluded),candidate_count=len(rows),rows=rows,metadata_by_path=proofs,metadata_read_bytes=read_total,parse_errors=errors,remote_flag_followup_candidates=positive,complete_actual_remote_block_member_whole_index_proof_verified_here=False,currentinput_anchor_exclusion_verified_here=False,new_capacity_credit_bytes=0,deleted_bytes=0,HTTP_upload_download_archive_reseal_Source_model_physics_replay_audit=0,baseline_and_caps_unchanged=True,source_sha256=sha(Path(__file__).read_bytes()))
 raw=json.dumps(v,sort_keys=True,separators=(',',':')).encode()+b'\n';assert len(raw)<=98304
 with out.open('xb')as f:f.write(raw)
 print(json.dumps(dict(candidates=len(rows),metadata_files=len(proofs),metadata_read_bytes=read_total,report_bytes=len(raw),followup=positive,new_credit=0)))
if __name__=='__main__':main()
