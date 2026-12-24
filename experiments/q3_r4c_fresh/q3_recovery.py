"""One pre-crossing recovery, shared by both solvers. No evaluator or scenario inputs."""
import math
import numpy as np
from experiments.v2855_confirmation_offline_runtime_adapters.budget import PREDICTION_FLOOR_M as FLOOR, STOP_TICKS

SCHEDULE=('brake_in_1','brake_in_2','manoeuvre','brake_out_1','brake_out_2')
def stopped(root):
    return (np.linalg.norm(root['velocity'][:2])<=.003 and abs(root['body'][4])<=.003
            and np.max(np.abs(root['controller_memory']['last_ctrl'][2:]))<=1.e-10)
def trigger(answer):
    if answer['planner']!='offset' or not .50<=answer['station_m']<=1.26:return False
    if answer['commands'] is None:return True
    row=next(c for c in answer['certificates'] if c['proof']==answer['proof'])
    return (row['progress_m']<.30 or abs(row['end_angle'])>.55 or
            row['proof']['static_lower_m']<FLOOR+.012)

def shapes():
    for v in (-.10,-.075):
        for a,b in [(0.,0.),(-.94,-.94),(.94,.94),(-.90,-.12),(.90,.12),(-.04,.04)]:
            yield np.c_[np.full(800,v),np.repeat([a,b],400)*v/1.32]

def signed_check(runner,fixed,policy,public,origin,commands,gear):
    assert gear in (-1,1)
    assert np.min(gear*commands[:,0])>=0
    initial=fixed.rpccr_pose.initial(origin)
    initial['state'][4]=origin['lateral_m_s']
    pred=runner.committed.control.predictor(fixed,runner.worker.exact,public,initial)
    proof,poses=runner.certify(pred,commands,gear,policy.Gate(public).footprint,policy,public)
    return dict(proof,native=origin['native_tick'],predicted_steps=len(commands)),poses

def apply(req,step,group,answer=None):
    from experiments.v2860_confirmation_g2_first_probe import check as entry
    from experiments.v2870_confirmation_g2_dynamic_inputs.forecast import dynamic_proof, family_prior
    from local_margin import tracking
    assert step in SCHEDULE and group in ('reverse','wait')
    if answer is not None:
        assert step==SCHEDULE[0]
        if not trigger(answer) or len(answer['certificates'])>=84 or req['remaining']<5200:return answer
    else:
        assert step!=SCHEDULE[0]
        answer=dict(planner='recovery',reason='safety_refusal',commands=None,proof=None,
                    native_reply=None,solver_calls=1,certificates=[],certificate_durations=[],forecast=req['window']['name'])
    runner,_,fixed,policy=entry.contracts()
    root,public,window=req['origin'],req['public'],req['window']
    assert window['tick']==root['native_tick']==req['history'][-1]['native_tick']
    base,bounds=[tuple(np.asarray(x) for x in window[k]) for k in ('base','bounds')]
    assert all(b.shape==(4301,2) and np.isfinite(b).all() for b in (*base,*bounds))
    assert (base[0]<=bounds[0]).all() and (bounds[0]<=bounds[1]).all() and (bounds[1]<=base[1]).all()
    assert answer['forecast']==window['name']
    goal,yaw=req['route']['goal_xy'],req['route']['goal_yaw']
    axis=family_prior(public)['moving_axis']
    fwd=np.array([math.cos(yaw),math.sin(yaw)])
    anchor=.5*(bounds[0][0]+bounds[1][0])
    prior=answer.get('selected_kind')
    answer['recovery']=dict(step=step,group=group,displaced_proposal=prior,applied=False)
    def probe(u,gear,index,kind):
        assert len(answer['certificates'])<84 and len(u)<=req['remaining']
        controls=np.vstack([u,np.zeros((STOP_TICKS,2))])
        static,poses=signed_check(runner,fixed,policy,public,root,controls,gear)
        proof=dynamic_proof(runner,policy,public,static,poses,bounds)
        old=dynamic_proof(runner,policy,public,static,poses,base)
        risk=tracking(u,proof,poses,runner,policy,public,'full')
        veto=proof['admitted'] and risk['refresh']
        if veto:proof=dict(proof,admitted=False)
        lo,hi=[a[:len(poses)] for a in bounds]
        clearance=policy.motion_tracker.paired_rectangle_clearance(policy.Gate(public).footprint,
                       poses,(lo+hi)*.5,(hi-lo)*.5)-runner.committed.shared.PADDING
        assert float(clearance.min())==proof['actor_lower_m']
        bad=np.flatnonzero(clearance<FLOOR)
        first=int(bad[0]) if len(bad) else None
        n=len(u)
        seg=dict(tracking=risk,tracking_veto=veto,old_actor_m=old['actor_lower_m'],old_admitted=old['admitted'],
                 motion_margin_m=float(clearance[:n+1].min()-FLOOR),brake_margin_m=float(clearance[n:].min()-FLOOR),
                 first_bad_offset=first,first_bad_stage=None if first is None else ('motion' if first<=n else 'brake'))
        end=poses[-1]
        dist=math.dist(end[:2],goal)
        angle=math.remainder(end[2]-yaw,math.tau)
        station=float((anchor-end[:2])@fwd)
        slack=min(proof['static_lower_m'],proof['actor_lower_m'])-FLOOR
        score=abs(station-1.73)+1.4*abs(angle)+.8*abs(end[axis]-goal[axis])-min(.08,slack)
        row=dict(motion_ticks=n,gear=gear,kind=kind,index=index,proof=proof,segment=seg,end_distance=dist,
                 end_angle=angle,progress_m=math.dist(root['body'][:2],goal)-dist,return_station=station,recovery_cost=score)
        answer['certificate_durations'].append(n)
        answer['certificates'].append(row)
        return row,u
    options=[]
    if step=='manoeuvre' and group=='reverse':
        for i,u in enumerate(shapes()):
            row,q=probe(u,-1,i,'reverse')
            if row['proof']['admitted'] and row['return_station']>=1.4:
                options.append((row,q))
    if not options:
        n=800 if step=='manoeuvre' else 1100
        row,u=probe(np.zeros((n,2)),-1 if step=='brake_out_1' and root['controller_memory']['last_ctrl'][2]<0 else 1,-3,
                    'pause' if step=='manoeuvre' else step)
        if row['proof']['admitted']:options.append((row,u))
    if options:
        row,u=min(options,key=lambda t:(t[0]['recovery_cost'],t[0]['index']))
        answer['recovery']['applied']=True
        answer.update(reason='recovery',commands=u.tolist(),proof=row['proof'],selected_kind=row['kind'],
                      selected=row['index'],terminal_prediction=[row['end_distance'],row['end_angle']])
    return answer
