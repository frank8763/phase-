"""Audit the original side check and the whole-track veto from the public certificates."""
import collections,contextlib,hashlib,json,math,zipfile
from pathlib import Path
from check_study import BASE,load,endpoint
def audit(row,lines,expected,guard):
    assert endpoint(row)==expected['ok']
    assert hashlib.sha256(lines).hexdigest()==row['original_file_sha256']['DECISIONS.jsonl']
    events=[json.loads(s)for s in lines.splitlines()]
    props={e['tick']:e['result']for e in events if e['kind']=='worker_result'and e.get('mode')=='candidate'}
    issued={e['tick']:e for e in events if e['kind']=='motion'}
    roots={e['tick']:e['budget_elapsed']for e in events if e['kind']=='worker_result'and e['mode']!='prefix'}
    assert len(roots)<=24 and all(0<=v<60 for v in roots.values())
    assert set(issued)=={t for t,v in props.items()if v['commands']is not None}
    counts=collections.Counter();exposures=[]
    for t,v in props.items():
        cs=v['certificates'];assert len(cs)<=84
        counts['checks']+=len(cs);counts['objective']+=v.get('effort',{}).get('objective',0)
        for j,c in enumerate(cs):
            p=c['proof'];s=c['segment'];r=s['tracking']
            assert p['predicted_steps']==c['motion_ticks']+2200
            allowance=.5*r['travel']*math.sin(.15)*min(1.,r['absolute_turn'])
            assert math.isclose(r['allowance'],allowance,rel_tol=1e-14,abs_tol=1e-14)
            assert r['static_spare']==p['static_lower_m']-.15
            whole=c['motion_ticks']>800 and r['static_spare']<allowance
            assert whole==r['whole_veto']
            side='side_min'in r
            raw=(r['side_min']<.15)if side else whole
            assert r['refresh']==((whole or raw)if guard else raw)
            if guard:assert r['side_decision']==raw
            else:assert 'side_decision'not in r
            counts['warnings']+=whole;counts['side']+=side
            if p['admitted']:assert not r['refresh']and not s['tracking_veto']
            if whole and not raw:
                chosen=(t in issued and issued[t]['proof']==p)
                assert side and s['tracking_veto']==guard and p['admitted']!=guard
                counts['executed_whole']+=chosen
                exposures.append((t,j,p['controls_sha256'],chosen))
    assert exposures==[(a['tick'],a['index'],a['sha'],a['same_as_executed']) for a in expected['extra']]
    for field in ('checks','side','executed_whole','warnings','objective'):
        assert counts[field]==expected[field],(field,row['key'],counts[field],expected[field])
    counts['overrides_or_blocked']=len(exposures);counts['exposed']=bool(exposures)
    return counts
def main():
    if not __debug__:raise RuntimeError('Run without -O')
    with contextlib.ExitStack()as stack:
        archives={}
        def get(source):
            _,series,key,_=source.split('/')
            if series not in archives:
                archives[series]=[stack.enter_context(zipfile.ZipFile(BASE/d/(series+'.zip')))for d in ('records','decisions')]
            a,b=archives[series]
            return json.loads(a.read(key+'.json')),b.read(key+'.jsonl')
        counts=collections.defaultdict(collections.Counter);reuse=0
        for label,f in [('N','ledger'),('sensitivity','sensitivity_ledger')]:
            for v in load('data/'+f+'.json'):
                key=v['key']
                for stage in ['old','new']:
                    if label=='N':source='runs/'+('q3_transit_fresh'if stage=='old'else'q3_n_whole_guard')+'/'+key+'/drive'
                    else:source=v['source_old'if stage=='old'else'source_guard']
                    skip=v.get('reused',False)and stage=='new'
                    if skip:
                        assert not v['old']['extra']and v['source_guard']==v['source_old']and v['old']['ok']==v['new']['ok']
                        reuse+=1;continue
                    counts[label,stage].update(audit(*get(source),v[stage],stage=='new'))
    o=counts['N','old']
    assert [o[k]for k in ('checks','side','overrides_or_blocked','exposed','executed_whole')]==[4699,31,18,15,11]
    assert counts['N','new']['executed_whole']==counts['sensitivity','new']['executed_whole']==0 and reuse==196
    print('Original N: 4699 checked, 31 side checks, 18 overrides in 15 trajectories, 11 executed.')
    print('Revised guard: 0 executed overrides in 188 reruns. 196 unexposed trajectories reused.')
if __name__=='__main__':main()
