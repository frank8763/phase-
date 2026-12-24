"""Offline reanalysis of exported records. Pure Python >= 3.9; no simulator or external data."""
from pathlib import Path
import hashlib,json,math,collections
d=Path(__file__).resolve().parent
def read(file):return json.loads((d/file).read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def test(p=False):
    for line in (d/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        h,k=line.split('  ',1)
        assert digest(d/k)==h,k
    ledger=read('audit/ledger.json');assert len(ledger)==352
    assert len({(v['batch'],v['case'],v['arm']) for v in ledger})==352
    assert sum(x['steps'] for x in ledger)==5395420
    assert all(x['strict']==(x['distance']<=.45 and x['heading']<=.15 and x['speed']<=.03 and x['clearance']>=.15)for x in ledger)
    def effect(batch,key):
        series=[v for v in ledger if v['batch']==batch and v['arm']in ('full','shooting')]
        vals={(v['case'],v['arm']):v[key] for v in series}
        cases=sorted(set(v['case']for v in series));deltas=collections.Counter()
        for k in cases:deltas[k.split('_')[0]]+=int(vals[k,'full'])-int(vals[k,'shooting'])
        assert len(deltas)*2==len(cases)
        dist={0:1}
        for v in deltas.values():
            f=collections.Counter()
            for total,n in dist.items():
                f[total+v]+=n;f[total-v]+=n
            dist=f
        p=sum(n for v,n in dist.items() if abs(v)>=abs(sum(deltas.values())))/(2**len(deltas))
        print(batch,key,'R/B',sum(vals[k,'full'] for k in cases),sum(vals[k,'shooting']for k in cases),'per arm',len(cases),'p',p)
        return p
    assert [effect(g,'strict')for g in ('N','F','S','S2')]==[.0224609375,.0005340576171875,.625,.75]
    assert [effect(g,'E')for g in ('N','F')]==[.02569580078125,.00003814697265625]
    gh=read('audit/geometry.json');assert len(gh)==128
    assert all(abs(math.dist(t['start'],t['goal'])-t['initial_trace'])<1e-6 for t in gh)
    print('N geometry (m)',min(t['direct']for t in gh),max(t['direct']for t in gh))
    changes=[v for v in read('audit/changes.json') if v['first']!=v['second']]
    assert len(changes)==15 and sum(not v['exit_checked_either'] for v in changes)==12 and all(v['early_change'] for v in changes)
    history=read('audit/history.json');assert len(history)==96
    for g,k,u in [('P','dwa',11),('Q','rpp',20)]:
        assert sum(v['E_terminal'] for v in history if v['batch']==g and v['method']==k)==u
    def records(g):
        p=d/g
        assert read(p/'CLOSE.json')['passed']
        hs=read(p/'HASHES.json')
        assert len(hs)==97 and all(digest(p/f)==h for f,h in hs.items())
        data={k:read(p/(k+'.json'))['rows'] for k in read(p/'READBACK.json')['keys']}
        assert len(data)==96 and all(len(v)<=1 for v in data.values())
        return {k:v[0]for k,v in data.items() if v}
    a,b,c=map(records,('S3','S4','S5c'))
    assert a.keys()==b.keys()==c.keys() and len(a)==83
    assert all(a[k]['original_status']==b[k]['original']==c[k]['original'] and a[k]['tick']==b[k]['tick']==c[k]['tick'] for k in a)
    for t in (50,100):
        f=[v for v in a.values() if not all(v['trials'][str(i)]['admit'] for i in (-t,0,t))]
        print('S3 ms',t*10,'marked refusals, releases, released then stopped',sum(x['original_status']!='release'for x in f),sum(x['original_status']=='release'for x in f),sum(x['strict']for x in f))
    fail=[k for k,r in b.items()if r['original']=='review_dynamic']
    assert len(fail)==6 and all(b[k]['cells']['both']['segment']=='action'for k in fail)
    neg=[sum(b[k]['cells'][v]['minimum']<0 for k in fail) for v in ('old','pose','forecast','both')]
    assert neg==[2,1,6,6] and all(all(v['minimum']>=0 for v in r['cells'].values()) for k,r in b.items() if k not in fail)
    print('S4 negative, [old,pose,forecast,both]',neg)
    for g in ('S','S2'):
        for t in ('review_dynamic','release'):
            s=[v for k,v in c.items() if k.startswith(g+'__') and v['original']==t]
            good=[v for v in s if v['backup'] and v['backup']['allow']]
            y=[v for v in good if v['both_reviews_fit'] and v['sum_below_cutoff']]
            assert all(len(v['attempts'])<=2 and v['original_checks']+len(v['attempts'])<=18 for v in s)
            print('S5c',g,t,'n, available, approved, fits additive time check',len(s),sum(bool(v['backup'])for v in s),len(good),len(y))
            assert len(good)==read('S5c/READBACK.json')['summary'][g][t]['approved']
    print('PASS: frozen summary records, not a new simulation')
if __name__=='__main__':
    if not __debug__: raise RuntimeError('Run without -O')
    test()
