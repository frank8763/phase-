"""Exercise the exact new modules on old roots. No execution-time substitution."""
import hashlib,importlib.util,json,gzip,sys
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent;B=D.parents[1]; R=B/'runs/q3_clock_k5b'
def test_roots(ctx):
    from experiments.v2855_confirmation_offline_runtime_adapters.tracking import CausalTracker
    from experiments.v2870_confirmation_g2_dynamic_inputs.forecast import family_prior
    from generate import intents,geometric
    from release_review import extend
    from k2_envelope import snapshot
    from switches import settings
    import k2_solver as sol
    assert Path(sol.__file__).resolve().parent==D
    spec=importlib.util.spec_from_file_location('old_reference',D.parent/'q3_clock_k5b/k2_solver.py')
    ref=importlib.util.module_from_spec(spec);spec.loader.exec_module(ref)
    p=R/'K101_A_live_full/drive'
    def read(x):return json.loads((p/x).read_bytes())
    def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,allow_nan=False).encode()).hexdigest()
    def boxhash(x):return hashlib.sha256(np.ascontiguousarray(x,dtype='<f8').tobytes()).hexdigest()
    with gzip.open(p/'vehicle/SENSORS.json.gz') as f:scans=json.load(f)
    events=[json.loads(l) for l in (p/'DECISIONS.jsonl').open()]
    roots={e['origin']['native_tick']:e['origin'] for e in events if e['kind']=='measured_root'}
    snaps={e['tick']:e for e in events if e['kind']=='k2_snapshot'}
    public=ctx[0].worker.public_setup(read('vehicle/SETUP.json'));family=family_prior(public)['family']
    task=read('PUBLIC_TASK.json')
    tr=CausalTracker(ctx[0].committed.reference.modules()[1].ref.GATES['RP-CCR-AXIS'],public,family)
    read_count=0;result={}
    for e in events:
        if e.get('kind')!='worker_result' or e.get('mode')!='candidate':continue
        a=e['result'];phase=a['reserve'].get('phase')
        if a['planner']!='offset' or phase in result:continue
        t=e['tick'];root=roots[t];lead=a['reserve']['lead']
        for pkt in scans[read_count:t//5+1]:tr.observe(pkt)
        read_count=t//5+1
        name,_,box,recent,_=snapshot(ctx,family,tr)
        assert [boxhash(v) for v in box]==[snaps[t]['low_sha'],snaps[t]['high_sha']]
        shifted=tuple(v[lead:] for v in extend(box,4301+lead,family))
        req=dict(origin=root,route=task,public=public,family=family,window=dict(observations=[list(map(float,v)) for v in recent]),
                 intents=intents(*geometric(root['body'],task['goal_xy'])))
        raw={};ranked={};seeds={}
        for method in ('full','shooting','ablated'):
            rank,res=settings(method)
            inp=dict(req,special=rank,residual_on=res)
            def run(mod):
                out,_,q,m=mod.search(inp,shifted,ctx,a['station_m']<=1.25,lead)
                assert q==a['reserve']['predicted_state'] and m==a['reserve']['predicted_memory']
                return out
            new=run(sol)
            if method!='ablated':assert new==run(ref)
            if method=='full':assert new==a['candidates']
            assert len({z['init_key'] for z in new})==12
            seeds[method]=digest(sorted((z['index'],z['init_key']) for z in new))
            raw[method]=digest(sorted(new,key=lambda z:z['index']))
            ranked[method]=[z['index'] for z in new]
        assert len(set(seeds.values()))==1 and raw['shooting']==raw['ablated']
        if phase=='exit':assert raw['full']==raw['ablated']
        result[phase]=dict(tick=t,lead=lead,seeds=seeds,unordered=raw,orders=ranked)
    assert set(result)=={'stage','cross','exit'}
    assert any(result[z]['unordered']['full']!=result[z]['unordered']['ablated'] for z in ['stage','cross'])
    return result
