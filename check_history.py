"""Recount the earlier same-road comparisons and the four-platform allocation ledger."""
from pathlib import Path
import collections,json,zipfile,hashlib
root=Path(__file__).resolve().parent
def read(path):return json.loads((root/path).read_bytes())
def sha(x):return hashlib.sha256(x).hexdigest()
def run():
    if not __debug__:raise RuntimeError('Run without -O')
    manifest=read('supplement_manifest.json')
    zindex=read('legacy/Z_index.json')
    assert len(zindex)==128
    with zipfile.ZipFile(root/'legacy/Z.zip')as a,zipfile.ZipFile(root/'legacy/Z_decisions.zip')as b:
        for k,v in zindex.items():
            row=json.loads(a.read(k+'.json'))
            assert sha(b.read(k+'.jsonl'))==row['original_file_sha256']['DECISIONS.jsonl']
            assert all(row[f]==v[f]for f in v)
    keys=set()
    for name in ('evidence','protocols'):
        with zipfile.ZipFile(root/(name+'.zip'))as z:
            for n in z.namelist():
                assert n not in keys and sha(z.read(n))==manifest[n][1],n
                keys.add(n)
    assert keys==set(manifest)
    with zipfile.ZipFile(root/'evidence.zip')as z:
        def get(q):return json.loads(z.read('history/'+q+'/READBACK.json'))
        for name,expected in (('v3650_q3_replication',[0,40]),('v3353_shooting_readback',[20,22]),('v3341b_dwa_summary',[0,13]),('v3343_rpp_readback',[0,12])):
            a=get(name);tot=a.get('totals',a.get('summary'))
            tot={k:v for k,v in tot.items() if isinstance(v,dict) and 'strict'in v}
            print(name,{k:v['strict']for k,v in tot.items()})
            assert sorted(v['strict']for v in tot.values())==expected
        j=get('v3326_paper_cadence')['rows'];h=get('v3372b_external_claims')
        assert len(j)==28
        b=collections.defaultdict(list)
        for k,q in j.items():
            assert h['groups'][k]['n']==len(q)
            b[k if k.startswith('Wang')else k.split()[0]].extend(q)
        def agg(rows):
            c=collections.Counter((r['new']['parked'],r['author']['parked'])for r in rows)
            z=[c[k]for k in [(1,1),(1,0),(0,1),(0,0)]]
            return dict(n=len(rows),cells=z,unknown=len(rows)-sum(z),parked=[sum(r[y]['parked']==True for r in rows)for y in ('new','author')],native=[sum(r[y]['native']==True for r in rows)for y in ('new','author')])
        original=read('report/context/cross.json')['aggregate']
        assert sum(map(len,b.values()))==2145
        assert sum(r['state']=='reused'for v in b.values()for r in v)==1425
        for name,rows in b.items():
            w=agg(rows);u=agg([r for r in rows if r['state']=='verified'])
            assert all(w[k]==original[name][k]for k in ('n','cells','native','parked'))
            assert u['n']+original[name]['reuse']==w['n']
            print(name,'allocations',len(rows),'stopped',w['parked'],'unknown',w['unknown'],'non-reused',u['n'],u['parked'])
    print('PASS. Historical platform definitions differ. No pooled rate is estimated.')
if __name__=='__main__':run()
