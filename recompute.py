"""Recreate all primary and sensitivity numbers from the included per-trajectory data.
Run python -B recompute.py after extracting this archive. Requires Python 3.10+ and NumPy.
No Phase checkout, simulator or network needed for this level of verification.
"""
from pathlib import Path
from collections import Counter
import json,hashlib,itertools,math,sys
import numpy as np
D=Path(__file__).resolve().parent; data=D/'data'
if not data.is_dir():data=D/'final'
def load(s):return json.loads((data/s).read_bytes())
if (D/'SHA256SUMS.txt').is_file():
    for l in (D/'SHA256SUMS.txt').read_text().splitlines():
        digest,name=l.split('  ',1)
        assert hashlib.sha256((D/name).read_bytes()).hexdigest()==digest,name
def paired(z,fam):
    by={l:sum(t for k,t in z.items()if k[:4]==l) for l in sorted(set(k[:4]for k in z))}
    assert len(z)==64 and len(by)==32
    delta=sum(by.values())
    # Independent enumeration by 16-layout halves. Include all zero differences.
    values=list(by.values())
    def sums(q):
        v=np.zeros(1,dtype=int)
        for d in q:v=np.r_[v+d,v-d]
        return Counter(v.tolist())
    L=sums(values[:16]);R=sums(values[16:])
    tails=sum(n*m for x,n in L.items() for y,m in R.items() if abs(x+y)>=abs(delta))
    p=tails/(2**32)
    rng=np.random.default_rng(32205003 if fam=='frequency' else 32194000)
    boot=np.zeros(100000,dtype=np.int64)
    for fa in '1234':
        for fr in ([.057,.073]if fam=='frequency'else [None]):
            vals=[v for k,v in by.items()if k[1]==fa and (fr is None or rates[k]==fr)]
            assert len(vals)==(4 if fr else 8)
            boot+=rng.choice(vals,(100000,len(vals))).sum(axis=1)
    return delta*100/64,np.percentile(boot*100/64,[2.5,97.5]),p
def equal(g,expected):
    v,ci,p=g
    assert abs(v-expected['pp'])<1e-10 and p==expected['p']
    np.testing.assert_allclose(ci,expected['ci_pp'],atol=1e-8)
m=load('summary.json');q=load('sensitivity_summary.json')
rates=load('frequency_by_layout.json')
rows=load('ledger.json');s=load('sensitivity_ledger.json')
assert len(rows)==128 and len(s)==256 and sum(x['reused']for x in s)==196
assert sum(not x['old']['extra'] and x['identical'] for x in rows)==113
assert sum(len(x['old']['extra'])for x in rows)==18 and sum(x['old']['executed_whole']for x in rows)==11
raw={}
for label,ref,g in [('NG32',m,rows),('speed',q['speed'],[r for r in s if r['key'][0]=='N']),('frequency',q['frequency'],[r for r in s if r['key'][0]=='F'])]:
    assert len(g)==128
    by={(r['case'],r['arm']):r for r in g}
    cases=sorted({r['case']for r in g})
    assert len(by)==128 and len(cases)==64
    tabs={}
    for stage in ('old','new'):
        a=ref[stage]
        for arm in ['full','shooting']:
            ys=[by[c,arm][stage] for c in cases];p=a[arm]
            for t in ys:
                assert t['ok']==(t['dist']<=.45 and t['heading']<=.15 and t['speed']<=.03 and t['minimum']>=.15 and t['bad_contacts']==0)
                assert stage=='old' or not t['executed_whole']
            assert sum(x['ok']for x in ys)==p['strict']
            assert sum(x['crossing']is not None for x in ys)==p['cross']
            assert sum(bool(x['empty']) for x in ys)==p['empty']
            assert sum(x['checks']for x in ys)==p['checks']
            assert sum(x['steps']for x in ys)==p['steps']
            assert min(x['minimum']for x in ys)==p['minimum']
        for name,field in [('paired','ok'),('empty','empty')]:
            z={c:int(bool(by[c,'full'][stage][field]))-int(bool(by[c,'shooting'][stage][field]))for c in cases}
            effect=paired(z,label);equal(effect,a[name])
            if name=='paired':
                tabs[stage]=z
                if stage=='new':raw[label]=effect[-1]
                print(label,stage,a['full']['strict'],a['shooting']['strict'],effect[0],list(map(float,effect[1])),effect[2])
    equal(paired({k:tabs['new'][k]-tabs['old'][k]for k in cases},label),ref['change_in_contrast'])
    for arm in ['full','shooting']:
        equal(paired({c:int(by[c,arm]['new']['ok'])-int(by[c,arm]['old']['ok']) for c in cases},label),ref['within'][arm])
order=sorted(raw,key=raw.get)
for i,k in enumerate(order):
    corrected=min(1,max(raw[j]*(3-h)for h,j in enumerate(order[:i+1])))
    assert corrected==q['holm'][k]
print('Recomputation OK. Exploratory Holm values:',q['holm'])
extras=load('additional_check.json')
for stage in ('old','new'):
    def contrast(arr):
        g={(r['case'],r['arm']):int(r[stage]['ok']) for r in arr if r['key'][0]=='N'}
        return {c:g[c,'full']-g[c,'shooting']for c in sorted(set(t[0]for t in g))}
    n=contrast(rows);z=contrast(s)
    equal(paired({c:n[c]-z[c] for c in n},'speed'),extras[stage])
clock=load('clock_check.json'); pairs=clock['pairs'];recs=clock['trajectories']
assert len(pairs)==16 and [sum(x[k]for x in pairs)for k in ['R1','R2']]==clock['strict_by_round']==[10,12]
assert sum(x['R1']!=x['R2']for x in pairs)==clock['reversals']==6
assert len(recs)==32 and len(set(x['key'] for x in recs))==32
assert dict(Counter(x['termination']for x in recs if not x['strict']))==clock['failures']
for mode,x in clock['groups'].items():
    a=[r for r in recs if r['outcome']==mode]
    assert len(a)==x['n'] and x['negative']=={k:sum(r['margin_mm'][k]<0 for r in a) for k in ['old','pose','forecast','both']}
new=[r for r in rows+s if not r.get('reused')]
assert len(new)==188 and sum(r['new']['steps']for r in new)==2280000
assert sum(not r['old']['extra']and bool(r['identical'])for r in new)==141
assert sum(bool(r['delta'])for r in new)==16
assert all(r['new']['bad_contacts']==0 and r['new']['minimum']>=.15 for r in new)
print('N speed contrast and AA32 repeatability OK. Actual reruns:',len(new),'steps:',sum(r['new']['steps']for r in new))
