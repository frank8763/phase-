"""Independently recount endpoints and finite-candidate events from decision logs.
Standard library only. Evaluates original data, never starts a vehicle.
"""
from collections import Counter
from pathlib import Path
import argparse, json, hashlib, zipfile
BASE=Path(__file__).resolve().parent
def load(path):return json.loads((BASE/path).read_bytes())
def digest(x):return hashlib.sha256(x).hexdigest()

def test(v):
    # Sum the two phase-specific differences *before* assigning signs.
    delta=Counter()
    for case,(a,b) in v.items():delta[case[:4]]+=int(a)-int(b)
    assert len(v)==2*len(delta) and set(Counter(k[:4]for k in v).values())=={2}
    d={0:1}
    for x in delta.values():
        f=Counter()
        for y,n in d.items():f[y+x]+=n;f[y-x]+=n
        d=f
    p=sum(n for y,n in d.items()if abs(y)>=abs(sum(delta.values())))/2**len(delta)
    return len(v),sum(a for a,b in v.values()),sum(b for a,b in v.values()),p
def handovers(lines):
    events=[json.loads(x)for x in lines.splitlines()]
    motion={x['end_tick']:x for x in events if x['kind']=='motion'}
    standalone={x['tick']:x['proof'] for x in events if x['kind']=='standalone'}
    search={x['tick']:x['result'] for x in events if x['kind']=='worker_result' and x['mode']=='candidate'}
    E=[];refused=[];selection=[]
    for t,m in motion.items():
        previous=search[m['tick']]
        assert previous['proof']==m['proof'] and len(previous['commands'])==t-m['tick']
        assert m['proof']['admitted'] and m['proof']['stopped']
        if min(v for v,*_ in previous['commands'])<.005 or t not in standalone:continue
        assert standalone[t]['native']==t and standalone[t]['predicted_steps']==2200
        if not standalone[t]['admitted']:
            assert t not in search
            refused.append(t);continue
        if t not in search:continue
        c=search[t]
        assert len(c['certificates'])<=84
        candidates=[a for a in c['certificates'] if a.get('kind')not in {'pause','reverse','brake_in_1','brake_in_2','brake_out_1','brake_out_2'}]
        if not candidates:continue
        assert all(a['proof']['predicted_steps']==a['motion_ticks']+2200 for a in candidates)
        if not any(a['progress_m']>=.005 and a['proof']['admitted'] for a in candidates):E.append(t)
        elif c['commands'] is None:selection.append(t)
    return E,refused,selection
def endpoint(r):
    res=r['records']['RESULT'];ca=r['records']['CAUSAL_AUDIT'];replay=r['records']['REPLAY']
    assert r['verified'] and res['classification']==r['status'] and ca['passed'] and replay['passed']
    assert res['stop_ticks']==ca['complete_stop_ticks']==2200
    assert res['vehicle_steps']==r['native_steps']==ca['native_ticks']==replay['replay_native']
    assert replay['contact_mismatched_ticks']==replay['maximum_qpos_qvel_ctrl_mocap_error']==0
    assert res['minimum_clearance_m']>=.15 and res['bad_contacts']==0
    success=ca['terminal_distance_m']<=.45 and abs(ca['terminal_heading_error_rad'])<=.15 and ca['terminal_speed_m_s']<=.03
    assert success==(r['status']=='strict_arrival')
    return success
def main():
    if not __debug__:raise SystemExit('Verification requires Python assertions. Remove -O.')
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--all',action='store_true',help='Also read every archival trajectory and log')
    args=ap.parse_args()
    idx=load('records/index.json');logs=load('decisions/index.json')
    assert set(idx)==set(logs) and sum(map(len,idx.values()))==2019
    assert sum(v['native_steps'] for a in idx.values()for v in a.values())==30031616
    selected={'N':['q3_transit_fresh'],'F':['q3_review_shift'],'G':['q3_r4c_fresh','q3_r4c_remainder'],'J':['q3_r5c_fresh_j','q3_r5c_fresh_jb']}
    if args.all:
        counts=Counter()
        for grp,entries in idx.items():
            with zipfile.ZipFile(BASE/'records'/(grp+'.zip')) as a,zipfile.ZipFile(BASE/'decisions'/(grp+'.zip'))as b:
                assert set(b.namelist())=={key+'.jsonl' for key in entries}==set(logs[grp])
                for key,v in entries.items():
                    r=json.loads(a.read(key+'.json'));h=logs[grp][key+'.jsonl']
                    assert all(r[k]==v[k] for k in v) and r['key']==key and sum(c[0] for c in r['controls'])==r['native_steps']
                    assert r['original_file_sha256']['DECISIONS.jsonl']==h['source_sha256']
                    assert digest(b.read(key+'.jsonl'))==h.get('redacted_sha256',h['source_sha256'])
                    assert 'tasks/'+r['task']+'.json' in a.namelist()
                    counts[v['status']]+=1
        print('All archived attempts, including repeats and censored runs:',dict(counts))
    ref=load('report/context/paired_check.json')
    for label,batches in selected.items():
        ev=load('report/events/'+label+'_events.json')
        expected={(t['case'],t['arm']):t for t in ev['rows']}
        outcomes={};empty={};tech=[];interrupt=[]
        for g in batches:
            with zipfile.ZipFile(BASE/'records'/(g+'.zip'))as a,zipfile.ZipFile(BASE/'decisions'/(g+'.zip'))as b:
                for k in idx[g]:
                    r=json.loads(a.read(k+'.json'));identity=tuple(k.rsplit('_',1))
                    if r['status']=='technical_censor':
                        assert g=='q3_r5c_fresh_j' and identity[1]=='full';tech.append(identity);continue
                    assert identity not in outcomes
                    if r['status']=='safety_anomaly':
                        assert k=='G306_A_shooting'
                        interrupt.append(identity);outcomes[identity]=False;continue
                    outcomes[identity]=endpoint(r)
                    raw=b.read(k+'.jsonl');u=expected[identity]
                    assert digest(raw)==u['decisions_sha']==r['original_file_sha256']['DECISIONS.jsonl']
                    z,refused,selector=handovers(raw)
                    assert (z,refused,selector)==(u['zero'],u['stoploss'],u['selector']),identity
                    empty[identity]=bool(z)
        assert len(outcomes)==128 and len(tech)==(8 if label=='J'else 0) and set(tech)<=set(outcomes)
        assert len(interrupt)==(1 if label=='G'else 0)
        pairs={k:(outcomes[k,'full'],outcomes[k,'shooting'])for k,a in outcomes if a=='full'}
        def check(name,v):
            w=ref[name].get('success',ref[name]);ans=test(v)
            assert ans==tuple(w[m]for m in ('n','first','second','p')),(name,ans)
            print(name,'(pairs, RP-CCR, shooting, exact two-sided p)',ans)
        check('G0' if label=='G' else label,pairs)
        if label=='G':
            check('G1',dict(pairs,G306_A=(pairs['G306_A'][0],True)))
            check('G_complete_layouts',{k:x for k,x in pairs.items()if not k.startswith('G306')})
        if label=='J':check('J_exclude_first',{k:x for k,x in pairs.items() if k[2:4]!='01'})
        if label in ('N','F'):
            result=test({k:(empty[k,'full'],empty[k,'shooting'])for k in pairs})
            assert result==dict(N=(64,5,16,.02569580078125),F=(64,7,32,.00003814697265625))[label]
            print(label,'finite-set handover events',result)
    print('PASS. Historical outcomes and sensitivity analyses are kept separate.')
if __name__=='__main__':main()
