"""Run the two frozen workers, metering only the local proposal stage."""
import contextlib, io, json, os, runpy, sys, time
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
full=here.parent/'v3323_local_margin'
dev=here.parent/'v3351_shooting_dev'
flag=os.environ['PHASE_PROPOSAL_ARM']
assert flag in ('full','shooting')
all05=os.environ['Q3_COMPONENT']=='all05'
assert not all05 or flag=='full'
sys.path[:0]=[str(root),str(full)]+([str(dev),str(here)] if all05 else [str(here),str(dev)])
source=here/'improved.py' if flag=='full' else here/'shoot_worker.py'
worker=runpy.run_path(str(source))
# Noncandidate queries have no local optimization. Do not load scipy for them.
data=sys.stdin.read()
req=json.loads(data)
sys.stdin=io.StringIO(data)
if req['mode']!='candidate':
    worker['main']()
    sys.exit(0)
import offset_solver as solver
assert Path(solver.__file__).resolve()==full/'offset_solver.py'
roll=solver.roll
lsq=solver.least_squares
stages=[]
rollouts=[]
elapsed=[]
def counted_roll(model,lib,x,legs):
    rollouts.append(int(sum(legs)))
    return roll(model,lib,x,legs)
def counted_fit(fun,z,**kwargs):
    r=lsq(fun,z,**kwargs)
    limit=kwargs['max_nfev']
    assert limit==(24,15)[len(stages)%2] and r.nfev<=limit
    stages.append([int(r.nfev),int(r.njev),len(z)])
    return r
solver.least_squares=counted_fit
solver.roll=counted_roll
if flag=='shooting':
    import shooting as planner
    assert Path(planner.__file__).resolve()==here/'shooting.py' 
    assert planner.roll is counted_roll and planner.least_squares is counted_fit
else:
    import transit as planner
    import shooting as support
    assert Path(planner.__file__).resolve()==here/'transit.py'
    assert Path(support.__file__).resolve()==(dev if all05 else here)/'shooting.py' 
    assert planner.roll is counted_roll and planner.least_squares is counted_fit
original=planner.search
def measured(*args,**kwargs):
    start=time.monotonic()
    r=original(*args,**kwargs)
    elapsed.append((time.monotonic()-start,len(rollouts)))
    return r
planner.search=measured
stream=io.StringIO()
with contextlib.redirect_stdout(stream):
    worker['main']()
answer=json.loads(stream.getvalue())
assert len(answer['certificates'])<=84
for cert in answer['certificates']:
    assert 'whole_veto' in cert['segment']['tracking'] and 'tracking_veto' in cert['segment']
    r=cert['segment']['tracking']
    assert r['refresh']==(r['whole_veto'] or r['side_decision'])
    if r['whole_veto']:
        assert not cert['proof']['admitted']
    if cert['proof']['admitted']:
        assert not cert['segment']['tracking_veto'] and not cert['segment']['tracking']['refresh']
if answer['planner']=='offset':
    assert len(elapsed)==1 and len(stages)==24
    duration,end=elapsed[0]
    counts=[n+j*(d+1)+i%2 for i,(n,j,d) in enumerate(stages)]
    assert sum(counts[1::2])==end
    if flag=='shooting':
        assert end==len(rollouts)
        ordered=sorted(answer['candidates'],key=lambda v:v['index'])
        assert [v['all_calls'] for v in ordered]==[counts[i:i+2] for i in range(0,24,2)]
        assert sum(v['dynamics_steps'] for v in ordered)==sum(rollouts)
    repair=answer['reserve'].get('recourse')
    answer['effort']=dict(search_seconds=duration,stages=stages,primary=sum(n for n,_,_ in stages),
        objective=sum(counts),integrated_steps=sum(rollouts[:end]),repair_steps=sum(rollouts[end:]),
        added_pool=repair['pool']-12 if repair else 0,returned_extra=sum(r['index']>=12 for r in answer['candidates']))
else:
    assert not stages and not rollouts and not elapsed
print(json.dumps(answer,allow_nan=False))
