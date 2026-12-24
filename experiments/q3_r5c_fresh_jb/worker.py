"""Run the two frozen workers, metering only the local proposal stage."""
import contextlib, io, json, os, runpy, sys, time
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
full=here.parent/'v3323_local_margin'
dev=here.parent/'v3351_shooting_dev'
flag=os.environ['PHASE_PROPOSAL_ARM']
assert flag in ('full','shooting')
sys.path[:0]=[str(root),str(full),str(here),str(dev)]
source=here/'improved.py' if flag=='full' else dev/'worker.py'
worker=runpy.run_path(str(source))
# Noncandidate queries have no local optimization. Do not load scipy for them.
data=sys.stdin.read()
req=json.loads(data)
step=req.pop('intervention')
state=req.pop('reentry')
assert state in ('off','first','later') and (state=='off' or (step is None and req['mode']=='candidate'))
os.environ['Q3_REENTRY_STATE']=state
sys.stdin=io.StringIO(json.dumps(req,allow_nan=False))
from q3_recovery import SCHEDULE,apply,signed_check
assert step is None or step in SCHEDULE
rear_memory=req['origin']['controller_memory']['last_ctrl'][2:]
if req['mode']=='hold' and min(rear_memory) < -1.e-10 and max(rear_memory) <= 1.e-10:
    worker['entry'].certify=lambda *args:signed_check(*args,-1)
if req['mode']=='candidate' and step is not None and step!=SCHEDULE[0]:
    answer=apply(req,step,os.environ['Q3_GROUP'])
    print(json.dumps(answer,allow_nan=False))
    sys.exit(0)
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
if step==SCHEDULE[0]:answer=apply(req,step,os.environ['Q3_GROUP'],answer)
assert len(answer['certificates'])<=84
for cert in answer['certificates']:
    assert 'whole_veto' in cert['segment']['tracking'] and 'tracking_veto' in cert['segment']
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
