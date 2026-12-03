"""Publish the next pair of already closed records without rerunning them."""
import json
from pathlib import Path
from experiments.manual_dec01_remaining.recover_publication import publish_fresh
from experiments.manual_dec02_stop_archive.close import save_same
R=Path(__file__).resolve().parents[2]
OUT=R/'runs/manual_dec04_remaining_after_archive'
TARGETS=[('SCCR','batch02_11'),('PRIEST','batch02_10')]
def main():
 out={}
 for method,task in TARGETS:
  owner=R/'runs'/f'manual_dec02_batch_{method.lower()}'/'assignments'/method/task
  result=json.loads((owner/'AFTERNOON_FORMAL_RESULT.json').read_bytes())
  files=[p for p in owner.rglob('*') if p.is_file() and not p.is_symlink() and not {'tmp','cache','analytical_cache','__pycache__'}.intersection(p.relative_to(owner).parts)]
  names=sorted({str(p.relative_to(R)) for p in files})
  root=OUT/('archive_'+method+'_'+task)
  try:
   proof=publish_fresh(root=root,tag=f'phase-dec04-recovered-{method.lower()}-{task}',code=names,members=names,summary=dict(result,commit_message=f'Recover closed {method} {task} archive',release_name=f'Recovered {method} {task} formal evidence',release_body='Existing closed result and task records; no numerical rerun.'))
   raw=json.dumps(proof,sort_keys=True,separators=(',',':')).encode()+b'\n'
   save_same(owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json',raw); save_same(owner/'formal_sync'/'REMOTE_CLOSURE.json',raw)
   out[f'{method}/{task}']={'passed':True,'release_id':proof.get('release_id')}
  except Exception as e: out[f'{method}/{task}']={'passed':False,'error':repr(e)}
 (OUT/'ARCHIVE_EXISTING_NEXT_RESULT.json').write_text(json.dumps(out,sort_keys=True,separators=(',',':'))+'\n')
 return int(any(not x.get('passed') for x in out.values()))
if __name__=='__main__': raise SystemExit(main())
