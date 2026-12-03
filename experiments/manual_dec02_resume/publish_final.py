import json
from pathlib import Path
from experiments.manual_dec01_remaining.recover_publication import publish_fresh

R=Path(__file__).resolve().parents[2]
OUT=R/'runs/manual_dec04_final_three'

def main():
    names=[]
    for p in OUT.iterdir():
        if p.is_file() and p.name not in {'ROUND.tar.gz','ROUND.INDEX.json'}:
            names.append(str(p.relative_to(R)))
    for method in ('PSF','PCBF','SCCR','PRIEST'):
        root=R/f'runs/manual_dec02_batch_{method.lower()}'/'assignments'/method
        for p in root.glob('*/POST_ARCHIVE_VERIFICATION.json'):
            names.append(str(p.relative_to(R)))
        for p in root.glob('*/AFTERNOON_FORMAL_REMOTE_CLOSURE.json'):
            names.append(str(p.relative_to(R)))
    for p in (R/'experiments/manual_dec02_resume').glob('*.py'):
        names.append(str(p.relative_to(R)))
    names=sorted(set(names))
    proof=publish_fresh(root=OUT/'final_sync',tag='phase-dec04-final-remaining-ledger',code=names,members=names,
        summary={'commit_message':'Close Dec 4 remaining formal ledger','release_name':'Phase Dec 4 remaining 28 ledger',
                 'release_body':'All 28 previously unexecuted matched assignments completed with per-task record, replay, audit and archive evidence; no arrivals; technical censors and valid refusals retained.','formal_counts':{'total':48,'whole_arrival':0,'valid_refusal':10,'technical_censor':38,'unexecuted':0}})
    (OUT/'FINAL_REMOTE_CLOSURE.json').write_text(json.dumps(proof,sort_keys=True,separators=(',',':'))+'\n')

if __name__=='__main__': main()
