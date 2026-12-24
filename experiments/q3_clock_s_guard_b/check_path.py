"""Qualification only. No plant, new layout, or physical command."""
import gzip, json, hashlib
from pathlib import Path
import numpy as np
def actual_path(ctx):
    from experiments.v2855_confirmation_offline_runtime_adapters.tracking import CausalTracker
    from experiments.v2870_confirmation_g2_dynamic_inputs.forecast import family_prior
    from k2_envelope import snapshot,trimmed_union
    from release_review import review
    from audit_live import check_whole
    R=Path(__file__).resolve().parents[2]/'runs'
    p=R/'q3_clock_l72/L106_A_live_shooting/drive'
    def get(f):return json.loads(f.read_bytes())
    def hh(a):return hashlib.sha256(np.ascontiguousarray(a,dtype='<f8').tobytes()).hexdigest()
    old=get(R/'q3_clock_l106_audit_b/L106_A_live_shooting.json')['extra']
    ev=[json.loads(x) for x in (p/'DECISIONS.jsonl').open()]
    snaps={x['tick']:x for x in ev if x['kind']=='k2_snapshot'}
    roots={x['origin']['native_tick']:x['origin'] for x in ev if x['kind']=='measured_root'}
    a=next(v['result'] for v in ev if v['kind']=='worker_result' and v.get('mode')=='candidate' and v['tick']==old['planning']['tick'])
    seq=np.array(a['commands']);c=a['certificates'][a['selected_check']]
    assert hh(seq)==c['request_sha']
    task=get(p/'PUBLIC_TASK.json');public=ctx[0].worker.public_setup(get(p/'vehicle/SETUP.json'))
    family=family_prior(public)['family'];tr=CausalTracker(ctx[0].committed.reference.modules()[1].ref.GATES['RP-CCR-AXIS'],public,family)
    with gzip.open(p/'vehicle/SENSORS.json.gz') as f:pkts=json.load(f)
    seen=0;records=[]
    for label in ('planning','refresh'):
        o=old[label];t=o['tick'];root=roots[t];h=o['guard']
        for v in pkts[seen:t//5+1]:tr.observe(v)
        seen=t//5+1
        _,_,box,hist,_=snapshot(ctx,family,tr)
        assert [hh(q) for q in box]==[snaps[t]['low_sha'],snaps[t]['high_sha']]
        stress=trimmed_union(box,hist,root['sim_time'],family)[0] if label=='planning' else None
        for n in (400,800,1600,2100):
            v=review(ctx,public,root,task,seq[:n],'motion',h,box,family,planning=label=='planning',stress_box=stress)
            a0=o['tests'][str(n)]
            check_whole(v['tracking'],h+n,v['proof'])
            assert v['proof']['static_lower_m']==a0['static'] and v['proof']['actor_lower_m']==a0['dynamic']
            assert v['tracking']['side_decision']==a0['tracking']['refresh']
            assert v['reason']==('review_tracking' if n==2100 else a0['reason'])
            assert v['allow']==(n in (400,800))
            records.append(dict(phase=label,tick=t,n=n,old=a0['reason'],new=v['reason']))
    return records
