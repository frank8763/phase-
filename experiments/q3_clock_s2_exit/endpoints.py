"""Scoring-only endpoints. No content from this file enters the planner."""
import json,math
from collections import Counter
import numpy as np
F=.24353421020226934
def summarize(folder,journal,result):
    def read(name):return json.loads((folder/name).read_bytes())
    steps=[e for e in journal if e['kind']=='clock_step']
    props={e['tick']:e['result'] for e in journal if e['kind']=='worker_result' and e['mode']=='candidate'}
    holds={e['tick']:e['proof'] for e in journal if e['kind']=='standalone'}
    assert len(steps)==len(holds)==result['decisions']
    prev=None;records=[];crosses=[];local=False;encounters=0
    entered=False
    for s in steps:
        t=s['tick'];a=props.get(t);hold=holds[t]
        assert hold['native']==t
        cs=[] if a is None else [c for c in a['certificates'] if 'prior_check' not in c and not c['kind'].endswith('_preview')]
        approved=[c for c in cs if c['admissible']]
        assert all(c['proof']['admitted'] and not c['segment']['tracking']['refresh'] and c['progress_m']>=.005 for c in approved)
        phase=a['reserve'].get('phase') if a else None
        if a and a['planner']=='offset':local=True
        if phase=='cross':entered=True
        if prev is not None:
            encounters+=1
            if not hold['admitted']:cat='hold_rejected'
            elif not cs:cat='unexamined'
            elif not approved:cat='empty'
            elif a['commands'] is None:cat='selection_veto'
            else:cat='retained'
            first=[c for c in cs if c['progress_m']>=.005]
            def mm(c):
                m=c['segment']['margins']
                return [1000*(c['proof']['static_lower_m']-F),1000*m['guard']['dynamic'],1000*m['action']['dynamic'],1000*m['brake']['dynamic']]
            best=max(first,key=lambda c:min(mm(c))) if first else None
            records.append(dict(tick=t,previous=prev,category=cat,phase=phase,checked=len(cs),eligible=len(approved),progress=len(first),
                hold_mm=1000*(min(hold['static_lower_m'],hold['actor_lower_m'])-F),
                best_mm=mm(best) if best else None,best_kind=best['kind'] if best else None,
                rejected=dict(Counter(z['reason'] for z in cs if not z['admissible'])),outcome=s['outcome']))
        if phase=='cross' and a.get('selected_kind') in ('cross','align','shorten'):
            c=a['certificates'][a['selected_check']]
            assert c['cross_screen'] and c['admissible'] and s['action']=='motion'
            after=holds.get(s.get('end_tick')) if s['outcome']=='release' else None
            crosses.append(dict(tick=t,kind=c['kind'],outcome=s['outcome'],next_hold=after['admitted'] if after else None,
                nominal=c['segment']['margins']['action']['dynamic'],
                refreshed=s['review']['margins']['action']['dynamic'] if s['review'] else None,
                lead=c['lead'],actual=s['delay']+s['guard']))
        prev=t if s['action']=='motion' and s['outcome']=='release' else None
    task=read('PUBLIC_TASK.json');actor=read('vehicle/SETUP.json')['actor'];yaw=task['goal_yaw']
    with np.load(folder/'vehicle/NATIVE_TRACE.npz',allow_pickle=False) as tr:
        x=tr['qpos']; w,i,j,k=x[:,3:7].T
        a=np.arctan2(2*(w*k+i*j),1-2*(j*j+k*k))-yaw
        n=np.asarray([math.cos(yaw),math.sin(yaw)])
        assert abs(n@np.asarray(actor['axis_xy']))<1e-8
        tail=(x[:,:2]-np.asarray(actor['anchor_xy']))@n-.44*np.abs(np.cos(a))-.375*np.abs(np.sin(a))-actor['radius_m']
        passed=np.flatnonzero(tail>=0)
        minimum=int(np.argmin(tr['clearance']))+1
    obs=read('CAUSAL_AUDIT.json')['observer']
    last=steps[-1];bad=result['termination']
    last_cat=records[-1]['category'] if records and records[-1]['tick']==last['tick'] else None
    if result['classification']=='strict_arrival':why='success'
    elif not holds[last['tick']]['admitted']:why='standalone_refused'
    elif bad in ('review_deadline','planner_brake_exhausted','refresh_brake_exhausted'):why='time_budget'
    elif bad.startswith('review_'):why=bad
    elif last_cat in ('empty','selection_veto'):why=last_cat
    elif bad in ('physical_horizon','remaining_horizon','candidate_no_fitting_span','decision_budget','motion_budget'):why='horizon'
    else:why=bad
    return dict(local=local,entered=entered,cross_submitted=bool(crosses),cross_released=any(c['outcome']=='release' for c in crosses),
        next_hold_checked=any(c['next_hold'] is not None for c in crosses),next_hold_passed=any(c['next_hold'] for c in crosses),
        rear_passed=bool(len(passed)),rear_first_tick=int(passed[0]+1) if len(passed) else None,receded=bool(len(passed) and tail[passed[0]:].min()<0),
        nearest_tick=minimum,terminal_reason=why,observer=obs,prior_motion=encounters,crosses=crosses,handoffs=records,
        **{cat:any(z['category']==cat for z in records) for cat in ['empty','selection_veto','hold_rejected','unexamined']})
