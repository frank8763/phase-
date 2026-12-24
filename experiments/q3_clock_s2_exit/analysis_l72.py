"""Paired whole-layout tests, joint stratified resampling and accounting."""
import itertools,math
from collections import defaultdict,Counter
import numpy as np
ARMS=('live_full','live_shooting','live_ablated')
def exact(deltas):
    # Zeros multiply numerator and denominator by the same factor.
    d=[int(d) for d in deltas if d!=0];n=len(d);obs=abs(sum(d))
    hist={0:1}
    for delta in d:
        nxt=defaultdict(int)
        for v,c in hist.items():
            nxt[v+delta]+=c;nxt[v-delta]+=c
        hist=nxt
    assert sum(hist.values())==2**n
    hits=sum(c for v,c in hist.items() if abs(v)>=obs)
    return dict(numerator=hits,denominator=2**n,p=hits/2**n)
def dist(x):
    a=[float(i) for i in x]
    if not a:return dict(n=0)
    q=np.quantile(a,[.5,.95,1.])
    return dict(n=len(a),mean=float(np.mean(a)),median=float(q[0]),p95=float(q[1]),worst=float(q[2]),minimum=min(a))
def metrics(rows,arm):
    data=[r[arm] for r in rows]
    s=[e for a in data for e in a['clock_steps']]
    re=[e for e in s if e['refresh_tick'] is not None]; rel=[e for e in s if e['outcome']=='release']
    m=[v['mechanism'] for v in data]
    return dict(n=len(data),strict=sum(a['strict'] for a in data),min_clearance=min(a['clearance'] for a in data),
        solver_rounds=sum(a['offsets'] for a in data),decisions=len(s),refreshed=len(re),released=len(rel),
        decision_outcomes=dict(Counter(e['outcome'] for e in s)),status=dict(Counter(v['status'] for v in data)),
        failure_histogram=dict(Counter(v['terminal_reason'] for v in m if v['terminal_reason']!='success')),
        stages={key:sum(bool(v[key]) for v in m) for key in ['local','entered','cross_submitted','cross_released','next_hold_checked','next_hold_passed','rear_passed','receded','empty','selection_veto','hold_rejected','unexamined']},
        timing=dict(planning_s=dist(e['planner_s'] for e in s),refresh_s=dist(e['refresh_s'] for e in re),
          queue_at_decision_s=dist(e['initial_debt'] for e in s),queue_at_refresh_s=dist(e['refresh_debt'] for e in re),
          release_age_since_refresh_s=dist(e['guard']*.01 for e in rel),
          reserved_s=dist((e['delay']+e['guard'])*.01 for e in rel),deadline_slack_s=dist(.01*e['guard']-e['refresh_s'] for e in re),
          max_packet_age_s=max(v['observer']['peak_age_ns']*1e-9 for v in m),packets=sum(v['observer']['count'] for v in m),
          older_than_50ms=sum(v['observer']['age_over_50ms'] for v in m),solver_search_s=dist(x for a in data for x in a['search_seconds'])),
        work={key:dict(total=sum(a[key] for a in data),per_trajectory=dist(a[key] for a in data))
            for key in ['certificates','primary','objective','integrated_steps','offsets','regular','charged']},
        incomplete_refresh=sum(1 for e in re if e['review'] is None),physical_time_s=dist(a['time'] for a in data),
        terminal_distance=dist(a['distance'] for a in data))
def summarize(rows,plan):
    assert len(rows)==len(plan)==16
    specs={p['case']:p for p in plan}; groups=defaultdict(dict)
    active=[r for r in rows if not r.get('excluded')]
    for r in active:
        p=specs[r['case']]
        assert p['layout']==r['layout'] and p['phase']==r['phase']
        groups[r['layout']][r['phase']]=r
    assert all(set(g)=={'A','B'} for g in groups.values()) and len(active)==len(groups)*2
    names=sorted(groups);assert names
    bycell=defaultdict(list);fam=[];freq=[]
    for i,k in enumerate(names):
        p=specs[k+'_A'];fam.append(p['family_index']+1);freq.append(p['omega'])
        assert p['omega']==specs[k+'_B']['omega']
        bycell[(fam[i],freq[i])].append(i)
    y=np.asarray([[[int(groups[k][p][a]['strict']) for a in ARMS] for p in 'AB'] for k in names],dtype=np.int32)
    assert y.shape==(len(names),2,3)
    # One common bank of bootstrap draws keeps all three arms paired.
    assert len(bycell)==4 and all(len(cell)==2 for cell in bycell.values())
    grid=[list(itertools.product(ids,repeat=2)) for _,ids in sorted(bycell.items())]
    ix=np.array([sum(g,()) for g in itertools.product(*grid)])
    assert ix.shape==(256,8)
    z=y.sum(axis=1); counts=z[ix].sum(axis=1)
    def compare(i,j):
        d=z[:,i]-z[:,j];x=y[:,:,i];y2=y[:,:,j];ell=len(names)
        def sub(ix):
            if not ix:return None
            ds=d[ix];return dict(layouts=len(ix),left=int(z[ix,i].sum()),right=int(z[ix,j].sum()),
                pp=float(ds.sum()*50/len(ix)),**exact(ds))
        ci=np.quantile((counts[:,i]-counts[:,j])*50./ell,[.025,.975]).tolist()
        leave=[float((d.sum()-u)*50./(ell-1)) for u in d] if ell>1 else []
        return dict(**sub(list(range(ell))),ci95_pp=ci,
            four=[int(np.sum((x==u)&(y2==v))) for u,v in [(1,1),(1,0),(0,1),(0,0)]],
            win_tie_loss=[int(np.sum(t)) for t in (d>0,d==0,d<0)],deltas=dict(zip(names,map(int,d))),
            family={str(q):sub([k for k,h in enumerate(fam) if h==q]) for q in sorted(set(fam))},
            frequency={str(q):sub([k for k,h in enumerate(freq) if h==q]) for q in sorted(set(freq))},
            leave_family_out={str(q):sub([k for k,h in enumerate(fam) if h!=q]) for q in sorted(set(fam))},
            leave_one_pp=[min(leave),max(leave)] if leave else None)
    ab=compare(0,1);ac=compare(0,2);cb=compare(2,1)
    for r in (ab,ac,cb):r['role']='exploratory'
    return dict(complete=True,eligible_layouts=len(names),excluded=sorted({v['layout'] for v in rows if v.get('excluded')}),
        three_arm_tasks=len(active),scored_trajectories=len(active)*3,AB=ab,AC=ac,CB=cb,
        arms={a:metrics(active,a) for a in ARMS},cell_counts={str(k):len(v) for k,v in bycell.items()})
