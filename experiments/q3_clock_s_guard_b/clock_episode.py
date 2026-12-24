"""Elapsed-time event simulation. Only the charged controller runs on the host clock."""
import os,time
import numpy as np
from experiments.v2884_confirmation_g3_episode_contract.drive import execute as original,identity
from experiments.v2884_confirmation_g3_episode_contract.episode import (DECISION_CAP,MOTION_CAP,WAIT_CAP,WAIT_TICKS,Episode,route_cursor,stopped_goal)
from experiments.v2855_confirmation_offline_runtime_adapters.budget import BrakeAuthority,DecisionBudget,STOP_TICKS
from clock_rules import CAP,STOP,GUARD,ticks,disposition
from release_review import review

def execute(backend,task,method,dynamic,emit):
    if os.environ['PHASE_CLOCK']=='paused':return original(backend,task,method,dynamic,emit)
    assert os.environ['PHASE_CLOCK']=='live' and dynamic and method=='RP-CCR' and STOP==STOP_TICKS
    path=np.asarray(task['path'])
    assert path.ndim==2 and path.shape[1]==3 and len(path)>=2 and np.isfinite(path).all()
    z=np.zeros((STOP,2))
    first=backend.measure()
    assert first['native_tick']==0
    p=backend.prefix_proof(first,STOP*2)
    retained=BrakeAuthority.from_proof(decision_tick=0,motion_ticks=STOP,end_tick=2*STOP,root_sha256=identity(first),proof=p,dynamic=True)
    backend.advance_stream(z)
    tick=STOP
    cursor=regular=waits=delayed=used=0
    reason,classification='decision_budget','bounded_nonarrival'
    for num in range(1,DECISION_CAP+1):
        start_ns=time.monotonic_ns()
        backend.begin(start_ns,regular)
        start=start_ns*1e-9-backend.initial_debt
        timer=DecisionBudget(seconds=60.-backend.initial_debt)
        root=backend.measure()
        assert root['native_tick']==tick and retained.remaining(tick,retained.root_sha256)==STOP
        rid=identity(root)
        cursor=route_cursor(path,root['body'],cursor)
        episode=Episode(method,dynamic)
        episode.tick=tick
        episode.motion=regular
        episode.waits=waits
        episode.decisions=num-1
        episode.begin(tick)
        proof,terminal=backend.standalone(root,z,timer)
        timer.remaining()
        emit(dict(kind='standalone',tick=tick,root_sha256=rid,proof=proof))
        hold_s=time.monotonic()-start
        action='none';u=None;planner_exit=None
        if not proof['admitted']:
            planner_exit='standalone_refused';classification='safety_refusal'
        else:
            episode.retain_standalone(rid,proof)
            if stopped_goal(terminal['body'],terminal['velocity'],task):planner_exit='predicted_terminal_pose'
            elif MOTION_CAP-regular<5:planner_exit='motion_budget'
            else:
                route=dict(path=path[cursor:].tolist(),goal_xy=task['goal_xy'],goal_yaw=task['goal_yaw'])
                result=backend.propose(root,route,MOTION_CAP-regular,timer)
                timer.remaining()
                for _ in range(result.solver_calls):episode.note_solver_call()
                for duration in result.certificate_durations:episode.note_candidate(duration)
                emit(dict(kind='decision',tick=tick,route_cursor=cursor,reason=result.reason,native_calls=result.solver_calls,candidate_durations=result.certificate_durations))
                if result.commands is not None:
                    u=np.asarray(result.commands,dtype=float)
                    sel=backend.last_candidate
                    pred=sel['planned_delay']
                    assert sel['certificates'][sel['selected_check']]['admissible']
                    assert len(u)<=MOTION_CAP-regular and np.isfinite(u).all()
                    assert (u[:,0]>=.005).all() and (u[:,0]<=.10).all() and (np.abs(u[:,1])<=u[:,0]/1.32+1e-12).all()
                    # Provisional authority covers the forecasted hold, command and a complete stop.
                    # This is never the authority used for physical release.
                    BrakeAuthority.from_proof(decision_tick=tick,motion_ticks=pred+len(u),
                          end_tick=tick+pred+len(u)+STOP,root_sha256=rid,proof=result.proof,dynamic=True)
                    episode.motion+=len(u)
                    action='motion'
                elif result.reason in ('safety_refusal','bounded_nonarrival') and regular==0 and waits<WAIT_CAP:
                    wait=backend.wait_proof(root,WAIT_TICKS+STOP,timer)
                    timer.remaining()
                    if wait['admitted']:
                        episode.commit_wait(rid,wait)
                        action='wait';u=z[:WAIT_TICKS]
                if action=='none':
                    info=backend.last_candidate['reserve']
                    why=info.get('time_stop')
                    planner_exit=('candidate_'+why) if why else ('remaining_horizon' if info.get('excluded_by_horizon') else 'no_admitted_motion')
                    classification=result.reason
        cost=time.monotonic()-start
        timer.remaining()
        d=ticks(cost)
        r=dict(kind='clock_step',tick=tick,number=num,initial_debt=backend.initial_debt,refresh_debt=0.,hold_s=hold_s,planner_s=cost,delay=d,action=action,duration=0 if u is None else len(u),planner_exit=planner_exit,
               guard=0,refresh_s=0.,ingest_s=0.,review=None,forecast=None,refresh_tick=None)
        if u is not None and d<STOP:
            # Advance both the vehicle and the actor. Solver time is charged once.
            assert 0<d<retained.remaining(tick,retained.root_sha256)
            backend.advance_stream(z[:d],True);used=d
            restart=time.monotonic()-backend.debt
            r['refresh_debt']=backend.debt
            fresh=backend.measure()
            assert fresh['native_tick']==tick+d
            window=backend.causal_window(fresh,'hold')
            age=time.monotonic()-restart
            g=ticks(age)+GUARD
            r.update(guard=g,forecast=window['name'],refresh_tick=tick+d,ingest_s=age)
            if d+g<STOP and tick+d+g+len(u)+STOP<=CAP:
                r['review']=review(backend.ctx,backend.public,fresh,task,u,action,g,window['bounds'],backend.family)
                if r['review']['allow']:
                    new=BrakeAuthority.from_proof(decision_tick=tick+d,motion_ticks=g+len(u),
                        end_tick=tick+d+g+len(u)+STOP,root_sha256=identity(fresh),proof=r['review']['proof'],dynamic=True)
            r['refresh_s']=time.monotonic()-restart
        r['outcome']=disposition(r)
        if r['outcome']!='release':
            reason=r['outcome']
            if u is not None:classification='bounded_nonarrival' if reason=='physical_horizon' else 'safety_refusal'
            emit(r)
            break
        assert r['review']['allow'] and d+g<STOP
        assert new.start_tick==tick+d+g+len(u)
        # Physical stepping, offline recording and independent scoring are not planner costs.
        backend.advance_stream(z[:g],True)
        backend.advance_stream(u)
        retained=new
        used=0
        tick=retained.start_tick
        regular,waits=episode.motion,episode.waits
        delayed+=d+g
        r.update(release_tick=tick-len(u),end_tick=tick)
        emit(r)
    assert retained.remaining(tick+used,retained.root_sha256)==STOP-used
    # Absorb the final, unused computation in the retained brake. There is no next decision.
    busy=(0 if r['outcome']=='release' else ticks(r['refresh_s']) if used else d)
    backend.advance_stream(z[:STOP-used],ending_busy=min(STOP-used,busy))
    final=backend.measure()
    n=final['native_tick']
    assert n==tick+STOP==2*STOP+regular+waits*WAIT_TICKS+delayed<=CAP
    if stopped_goal(final['body'],final['velocity'],task):classification='strict_arrival'
    result=dict(execution='captured',observer_packets=backend.n,observer_wall_ns=backend.sum_ns,terminal_queue_s=backend.debt,classification=classification,termination=reason,decisions=num,motion_ticks=regular,
                waits=waits,stop_ticks=STOP,vehicle_steps=n,charged_delay_ticks=delayed,final_brake_before_veto=used)
    emit(dict(kind='terminal',**result))
    return result
