"""Preflight with archived K inputs and no simulated vehicle. Non-mutating."""
import os,sys,json,gzip,time,hashlib,math
from pathlib import Path
from types import SimpleNamespace
import numpy as np
D=Path(__file__).resolve().parent;B=D.parents[1];O=B/'runs'/D.name;K=B/'runs/q3_clock_pilot'
sys.path[:0]=[str(D),str(B),str(D.parent/'v3326_paper_cadence')]
from cadence import read,sha,save,verify
verify()
os.environ.update(PHASE_CLOCK='live',PHASE_LOCAL_ARM='full',PHASE_FORECAST_ARM='full',PHASE_RECOURSE='fixed')
import drive,k2_backend,clock_episode,audit_live
from k2_envelope import snapshot
from live_bounds import from_tracker
from release_review import review
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2884_confirmation_g3_episode_contract.episode import route_cursor
from clock_rules import disposition
from schedule import tests
assert tests() and drive.FrozenBackend is k2_backend.RecoveryBackend
import cross_filter
assert Path(cross_filter.__file__).resolve().parent==D and cross_filter.tests()
# Negative regression against the two arms' old selections. No plant or
# prospective data; no version may use this test as an online lookup table.
counterexamples={'full':0,'shooting':0}
for f in sorted((B/'runs/q3_clock_k5').glob('K*_live_*/drive/DECISIONS.jsonl')):
    for line in f.open():
        e=json.loads(line)
        if e.get('kind')!='worker_result' or e.get('mode')!='candidate':continue
        a=e['result']
        if a.get('selected_kind')!='cross':continue
        c=a['certificates'][a['selected_check']]
        if c['segment']['margins']['action']['dynamic'] < .005:
            assert c['admissible'] and not cross_filter.retain(c)
            counterexamples[f.parents[1].name.split('_')[-1]]+=1
assert min(counterexamples.values())>0
assert all(Path(m.__file__).resolve().parent==D for m in (drive,k2_backend,clock_episode,audit_live))
assert all(sha(B/n)==v for n,v in read(O/'INPUT_HASHES.json').items())
ctx=entry.contracts()
records=[]
class OldPrefix:
    count=0
    actor=True
    def __init__(self,packets):
        self.packets=packets;self.sensor_rows=[packets[0]]
    def scan(self):
        if self.sensor_rows[-1]['native_tick']!=self.count:
            self.sensor_rows.append(self.packets[self.count//5])
        return self.sensor_rows[-1]
    def step(self,v,w,extra):
        if self.count>=2200 or v or w or extra:raise AssertionError('outside initial recorded zero prefix')
        self.count+=1
for case in ['K101_A','K102_A']:
    old=K/(case+'_live_full')/'drive'
    with gzip.open(old/'vehicle/SENSORS.json.gz','rt')as stream:packets=json.load(stream)
    ev=[json.loads(l)for l in (old/'DECISIONS.jsonl').read_text().splitlines()]
    public=ctx[0].worker.public_setup(read(old/'vehicle/SETUP.json'))
    task=read(old/'PUBLIC_TASK.json'); vehicle=OldPrefix(packets)
    roots={e['origin']['native_tick']:e['origin']for e in ev if e['kind']=='measured_root'}
    result=[]
    def emit(v):json.dumps(v,allow_nan=False);result.append(v)
    with drive.MeasuredBackend(vehicle,public,ctx[2],task,'RP-CCR',O,{},emit)as backend:
        backend.query_policy=False;backend.enabled=False;backend.setup_forecast(ctx)
        p=backend.prefix_proof(roots[0],4400)
        assert p==next(e for e in ev if e.get('mode')=='prefix' and e['kind']=='worker_result')['result']['proof']
        backend.advance_stream(np.zeros((2200,2)))
        root=roots[2200]
        backend.begin(time.monotonic_ns(),0)
        proof,_=backend.standalone(root,np.zeros((2200,2)),DecisionBudget())
        assert proof['admitted']
        t=time.monotonic()
        mode,_,bounds,_=from_tracker(ctx,backend.family,backend.track,False)
        oldtime=time.monotonic()-t
        w=backend.forecast_at_root
        delta=max(float(abs(a-np.asarray(b)).max())for a,b in zip(bounds,w['bounds']))
        assert 'joint_'+mode==w['name'] and delta<1e-6,delta
        path=np.array(task['path']);idx=route_cursor(path,root['body'],0)
        route=dict(path=path[idx:].tolist(),goal_xy=task['goal_xy'],goal_yaw=task['goal_yaw'])
        sets=[]
        for arm in ('full','shooting','ablated'):
            os.environ['PHASE_PROPOSAL_ARM']=arm
            backend.begin(time.monotonic_ns()-int(1.e9*(backend.last_snapshot+.18)),0)
            v=backend.propose(root,route,24000,DecisionBudget())
            a=backend.last_candidate
            assert a['reserve']['arm']==arm and a['reserve']['stage_residuals']==(arm=='full') and a['reserve']['stage_ranking']==(arm!='shooting')
            assert a['planner'] in ('native','offset') and len(a['certificates'])<=18
            if a['planner']=='offset':
                sets.append(sorted(r['init_key']for r in a['candidates']))
                assert len(set(sets[-1]))==12
            if a.get('reserve',{}).get('phase')=='stage':
                assert any(z['kind']=='entry_preview' for z in a['certificates'])
                for z in a['certificates']:
                    if 'prior_check'in z:audit_live.check_preview(z,a['certificates'],a,ctx,public,root,task,tuple(np.asarray(b)for b in w['bounds']),backend.family)
            if v.commands is not None:
                c=a['certificates'][a['selected_check']]
                rec=review(ctx,public,root,task,np.asarray(v.commands),'motion',c['lead'],w['bounds'],backend.family,planning=True)
                assert rec['allow'] and rec['proof']==v.proof
            records.append(dict(case=case,arm=arm,max_bound_delta=delta,full_snapshot_s=oldtime,
                    new_snapshot_s=backend.last_snapshot,search_s=a['effort']['search_seconds'],
                    certificates=len(a['certificates']),planner=a['planner'],selected=v.commands is not None))
            print(records[-1],flush=True)
        if sets:
            assert len(sets)==3
            # The two live lead times are measured separately. Warm starts are a function of
            # the predicted vehicle pose. Verify the bank at an identical projected state below.
            import k2_solver as ks
            from generate import intents,geometric
            q=np.array(a['reserve']['predicted_state'])
            ys=task['goal_yaw'];goal=np.array(task['goal_xy'])
            req=dict(origin=root,window=w,family=backend.family,intents=intents(*geometric(root['body'],goal)))
            req['guide']=ks.timing_guide(req,tuple(np.array(x) for x in w['bounds']))
            banks=[]
            for special in (False,True):
                bank=[]
                for j in range(12):
                    *_,legs,seed=ks.placement(dict(req,special=special),tuple(np.array(x) for x in w['bounds']),q,ys,goal,j,5.,False)
                    bank.append((tuple(legs),tuple(np.clip(seed,np.tile([.05]+[-.999]*4,len(legs)),np.tile([1.]+[.999]*4,len(legs))))))
                assert len(set(bank))==12
                banks.append(bank)
            assert banks[0]==banks[1]
        for invalid in [packets[439],packets[440],dict(packets[440],native_tick=2210,time=22.10)]:
            try:backend.track.observe(invalid)
            except ValueError:pass
            else:raise AssertionError('observer fault accepted')
assert {r['planner']for r in records}=={'native','offset'}
# Replay one archived measured intersection root as data only. Issue no
# physics command, read no packet beyond that snapshot, check both solvers.
archive=B/'runs/q3_clock_k2/K101_A_live_full/drive'
ev=[json.loads(l)for l in (archive/'DECISIONS.jsonl').read_text().splitlines()]
t=next(e['tick']for e in ev if e['kind']=='worker_result' and e['result'].get('reserve',{}).get('phase')=='cross')
root=next(e['origin'] for e in ev if e['kind']=='measured_root' and e['origin']['native_tick']==t)
with gzip.open(archive/'vehicle/SENSORS.json.gz','rt')as stream:packets=json.load(stream)[:t//5+1]
task=read(archive/'PUBLIC_TASK.json')
public=ctx[0].worker.public_setup(read(archive/'vehicle/SETUP.json'))
vehicle=OldPrefix(packets);vehicle.sensor_rows=packets;vehicle.count=t
with drive.MeasuredBackend(vehicle,public,ctx[2],task,'RP-CCR',O,{},emit)as backend:
    backend.query_policy=False;backend.enabled=False;backend.setup_forecast(ctx)
    for pkt in packets:backend.track.observe(pkt)
    backend.n=len(packets);backend.sum_ns=int(.26*backend.n*50000000)
    backend.begin(time.monotonic_ns(),1600)
    proof,_=backend.standalone(root,np.zeros((2200,2)),DecisionBudget())
    assert proof['admitted']
    path=np.array(task['path']);idx=route_cursor(path,root['body'],0)
    route=dict(path=path[idx:].tolist(),goal_xy=task['goal_xy'],goal_yaw=task['goal_yaw'])
    for arm in ('full','shooting','ablated'):
        os.environ['PHASE_PROPOSAL_ARM']=arm
        backend.begin(time.monotonic_ns()-int(1.e9*(backend.last_snapshot+.18)),1600)
        v=backend.propose(root,route,22400,DecisionBudget())
        a=backend.last_candidate
        assert a['reserve']['arm']==arm and a['reserve']['stage_residuals']==(arm=='full') and a['reserve']['stage_ranking']==(arm!='shooting')
        assert a['reserve']['phase']=='cross' and len(a['candidates'])==12 and len(a['certificates'])<=18
        cross_checks=[z for z in a['certificates'] if z['kind'] in ('cross','align','shorten')]
        assert sum(c['admissible']for c in cross_checks)<=6
        assert all(c['cross_screen']==cross_filter.retain(c)for c in cross_checks)
        if a['commands'] is not None and a['selected_kind']!='meter':
            c=a['certificates'][a['selected_check']]
            assert c['cross_screen'] and c['segment']['margins']['action']['dynamic']>=.005
            from k2_envelope import trimmed_union
            w=backend.forecast_at_root
            prebox=tuple(np.asarray(b) for b in w['bounds'])
            diag_box,diag_meta=trimmed_union(prebox,w['observations'],root['sim_time'],backend.family)
            assert diag_meta==a['reserve']['stress_prefilter']
            replay=review(ctx,public,root,task,np.asarray(a['commands']),'motion',c['lead'],prebox,backend.family,planning=True,stress_box=diag_box)
            assert replay['allow'] and replay['stress']==c['segment']['stress'] and replay['stress']['allow']
        for c in a['certificates']:
            if 'prior_check'in c:audit_live.check_preview(c,a['certificates'],a,ctx,public,root,task,tuple(np.asarray(b)for b in backend.forecast_at_root['bounds']),backend.family)
        records.append(dict(case='K101_A',tick=t,arm=arm,planner='cross',certificates=len(a['certificates']),selected=a.get('selected_kind')))
        print(records[-1],flush=True)
r=dict(tick=2200,action='motion',duration=1600,delay=2090,guard=105,refresh_s=.45,review=dict(allow=True))
for overrides,want in [({},'release'),({'delay':2095},'refresh_brake_exhausted'),({'delay':2200},'planner_brake_exhausted'),
        ({'refresh_s':1.05001},'review_deadline'),({'review':dict(allow=False,reason='review_dynamic')},'review_dynamic'),
        ({'tick':27980},'physical_horizon')]:
    assert disposition(dict(r,**overrides))==want
from matched_root import test_roots
same_input=test_roots(ctx)
from rpccr_whole_track_guard import protect
from guard_test import check as check_record
import release_review
assert release_review.protect is protect
tests_guard=check_record(protect)
from check_path import actual_path
path_report=actual_path(ctx)
from s2_order import exit_prefixes
import s2_order
assert Path(s2_order.__file__).resolve().parent==D
u=[(np.zeros((n,2)),dict(index=i)) for i,n in [(8,1600),(6,2100),(3,800)]]
checks=[(j,len(x)) for x,j in exit_prefixes(u,24000)]
assert checks[:6]==[(8,800),(8,400),(8,160),(8,80),(6,1600),(6,800)]
assert all(n<=165 for j,n in [(j,len(x)) for x,j in exit_prefixes(u,165)])
assert not list(exit_prefixes(u,79))
old=read(B/'runs/q3_clock_s_exit_probe/S202_B_live_full.json')['record']
assert [(r['index'],r['n']) for r in old['slot_replay']]==checks[:6]
assert [r['n'] for r in old['slot_replay'] if r['eligible']]==[160,80]
for file in ['clock_episode.py','clock_rules.py','cross_filter.py','k2_solver.py','rpccr_whole_track_guard.py','release_review.py','audit.py','audit_live.py','cases.json','k2_backend.py','k2_envelope.py','switches.py','schedule.py']:
    assert sha(D/file)==sha(D.parent/'q3_clock_s_guard_b'/file),file
save(O/'GATE_TEST.json',dict(passed=True,exit_order=checks,guard_tests=tests_guard,guard_path=path_report,matched_roots=same_input,negative_examples=counterexamples,boundary_checks=18,records=records,new_physical_steps=0,zero_fresh_cases=True))
