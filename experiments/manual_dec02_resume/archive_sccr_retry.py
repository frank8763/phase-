import json
from pathlib import Path
from experiments.manual_dec01_remaining.recover_publication import publish_fresh
from experiments.manual_dec02_stop_archive.close import save_same

R = Path(__file__).resolve().parents[2]
OUT = R / 'runs/manual_dec04_remaining_after_archive'

def main():
    owner = R / 'runs/manual_dec02_batch_sccr/assignments/SCCR/batch02_11'
    result = json.loads((owner / 'AFTERNOON_FORMAL_RESULT.json').read_bytes())
    files = [p for p in owner.rglob('*') if p.is_file() and not p.is_symlink()
             and not {'tmp','cache','analytical_cache','__pycache__'}.intersection(p.relative_to(owner).parts)]
    names = sorted({str(p.relative_to(R)) for p in files})
    marker = OUT / 'SCCR_batch02_11_archive_retry_marker.json'
    marker.write_text(json.dumps({'task': 'SCCR/batch02_11', 'purpose': 'remote readback retry', 'rerun': False}, sort_keys=True) + '\n')
    names.append(str(marker.relative_to(R)))
    proof = publish_fresh(root=OUT / 'archive_SCCR_batch02_11_retry2',
        tag='phase-dec04-recovered-sccr-batch02_11-retry', code=names, members=names,
        summary=dict(result, commit_message='Recover closed SCCR batch02_11 archive retry',
                     release_name='Recovered SCCR batch02_11 formal evidence retry',
                     release_body='Existing closed result and task records; no numerical rerun.'))
    raw = json.dumps(proof, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    save_same(owner / 'AFTERNOON_FORMAL_REMOTE_CLOSURE.json', raw)
    save_same(owner / 'formal_sync/REMOTE_CLOSURE.json', raw)
    (OUT / 'ARCHIVE_SCCR_RETRY_RESULT.json').write_text(json.dumps(
        {'passed': True, 'release_id': proof.get('release_id')}, sort_keys=True) + '\n')

if __name__ == '__main__':
    main()
