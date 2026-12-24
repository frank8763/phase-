"""A data-only K5b candidate process, with no plant, actor truth or future packets."""
import os
os.environ.update(MUJOCO_GL='osmesa',PYOPENGL_PLATFORM='osmesa',LIBGL_ALWAYS_SOFTWARE='1',GALLIUM_DRIVER='llvmpipe',LP_NUM_THREADS='1',MESA_GLTHREAD='false',MESA_SHADER_CACHE_DISABLE='true')
import json,sys,time,math,hashlib
from pathlib import Path
import numpy as np
from schedule import latest_span,schedule_cost,grid,STOP,GUARD
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(HERE),str(ROOT),str(HERE.parent/'v3323_local_margin')]
from experiments.q3_clock_pilot.improved import native_proposal,verify_request
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2870_confirmation_g2_dynamic_inputs.forecast import family_prior
from experiments.v2887_confirmation_g3_candidate_selection.select_candidate import profile_requests
from experiments.v2884_confirmation_g3_episode_contract.episode import DURATIONS
from experiments.v2855_confirmation_offline_runtime_adapters.budget import PREDICTION_FLOOR_M as F
from local_margin import error,align,final_score
from release_review import review,extend
from cross_filter import retain, MAX_ADMITTED_CROSSINGS
from generate import intents,geometric

def run(req,ctx,meta):
    assert verify_request(req)=='candidate'
    assert req['dynamic'] and req['method']=='RP-CCR' and req['advice'] is None
    assert len(req['history'])==1 and req['reply'] is None and req['source']=={}
    root,public,window=req['origin'],req['public'],req['window']
    assert root['native_tick']==window['tick'] and window['name'].startswith('joint_')
    t=root['native_tick'];task=req['route'];yaw=task['goal_yaw'];goal=task['goal_xy']
    bounds=tuple(np.asarray(a,dtype=float)for a in window['bounds'])
    assert all(a.shape==(4301,2) and np.isfinite(a).all() for a in bounds) and (bounds[0]<=bounds[1]).all()
    prior=family_prior(public);family=prior['family'];a=prior['moving_axis'];b=1-a
    station=((bounds[0][0,b]+bounds[1][0,b])*.5-root['body'][b])*(math.cos(yaw),math.sin(yaw))[b]
    local=station<=2.55
    from switches import settings
    arm=os.environ['PHASE_PROPOSAL_ARM']
    special,residual_on=settings(arm)
    def spent():return (time.monotonic_ns()-meta['start_ns'])*1e-9+meta['debt_s']
    util=meta['util']
    assert .0<=util<=1. and 0<=spent()<60
    lead=schedule_cost(spent(),station,util,local)
    regular=meta['regular']
    limit=min(req['remaining'],latest_span(t,regular,lead))
    reserve=dict(arm=arm,stage_ranking=special,stage_residuals=residual_on,source='geometric' if special else 'shooting',lead=lead,util=util,scheduled_limit=limit)
    checks=[];metric=dict(primary=0,objective=0,integrated_steps=0,repair_steps=0,added_pool=0,returned_extra=0,search_seconds=0.)
    out=dict(reason='bounded_nonarrival',solver_calls=0,certificate_durations=[],proof=None,commands=None,native_reply=None,
             certificates=checks,planner='budget',forecast=window['name'],reserve=reserve,station_m=float(station),effort=metric)
    if limit<5:
        reserve['time_stop']='no_fitting_span'
        return out
    out['solver_calls']=1
    if local:
        import k2_solver as sol
        assert Path(sol.__file__).resolve()==HERE/'k2_solver.py'
        shifted=tuple(y[lead:]for y in extend(bounds,4301+lead,family))
        args=dict(req,family=family,special=special,residual_on=residual_on,intents=intents(*geometric(root['body'],goal)))
        candidates,elapsed,q,mem=sol.search(args,shifted,ctx,station<=1.25,lead)
        reserve.update(search_seconds=elapsed,order=[r['index']for r in candidates],predicted_state=q,predicted_memory=mem)
        metric.update(primary=sum(sum(r['primary_calls'])for r in candidates),
                      objective=sum(sum(r['all_calls'])for r in candidates),
                      integrated_steps=sum(r['dynamics_steps']for r in candidates),search_seconds=elapsed)
        assert len(candidates)==12 and all(r['primary_calls'][0]<=14 and r['primary_calls'][1]<=6 for r in candidates)
        out.update(planner='offset',candidates=candidates)
        phase=candidates[0]['mode']
        options=[(sol.tape(r['x'],r['legs'])[:r['legs'][0]],r) for r in candidates]
    else:
        assert Path(req['out']).parent==ROOT/'runs'
        reply=native_proposal('RP-CCR',*ctx[:3],public,root,req['history'][0],task,{},Path(req['out']))
        assert reply.get('code')!=5 and 'technical_error' not in reply
        plan=profile_requests(reply)
        out.update(planner='native',native_reply=reply)
        phase='approach';options=[(plan,dict(index=-1))]
    reserve['phase']=phase
    # A wider, history-derived union is a causal ranking screen. It cannot
    # authorize motion and is applied to both RP-CCR and direct shooting.
    stress_box=None;stress_meta=None
    if local and phase=='cross':
        from k2_envelope import trimmed_union
        stress_box,stress_meta=trimmed_union(
            bounds,window.get('observations',[]),
            float(root['sim_time']),
            family)
        reserve['stress_prefilter']=stress_meta
    seen=set()
    cross_admitted=0
    def too_late():
        # Same soft dispatch limit for both arms. Hard release is independently measured after return.
        if len(checks)>=18 or spent()>=13.50:
            reserve['time_stop']='check_cap' if len(checks)>=18 else 'dispatch_cutoff'
            return True
        return False
    def trial(u,idx,kind):
        nonlocal cross_admitted
        crossing=phase=='cross' and kind in ('cross','shorten','align')
        if crossing and cross_admitted>=MAX_ADMITTED_CROSSINGS:return None
        if too_late():return None
        n=len(u)
        assert n in DURATIONS
        key=hashlib.sha256(np.ascontiguousarray(u,dtype='<f8').tobytes()).hexdigest()
        if key in seen:return None
        seen.add(key)
        # Re-estimate the handover at the end of this particular full check.
        # Calibrated once from the earlier development run. The actual delay
        # continues to be measured independently. Charge a projected preview
        # when staging or when a through move may need an outlet check.
        eta=.52 if kind=='stage' else (.33 if kind=='cross' else .25)
        h=grid((spent()+.31)*(1+util)+1.+max(.08,meta['snapshot_s'])+eta)
        h=max(105,min(2195,h))
        if n>min(req['remaining'],latest_span(t,regular,h)):
            reserve['excluded_by_horizon']=reserve.get('excluded_by_horizon',0)+1
            return None
        chk=review(ctx,public,root,task,u,'motion',h,bounds,family,planning=True,stress_box=(stress_box if crossing else None))
        proof=chk['proof']
        end,ang=error(chk['projected_end'],goal,yaw)
        static=proof['static_lower_m']-F;dynamic=proof['actor_lower_m']-F
        margins=chk['margins']; stress=chk.get('stress')
        segment=dict(tracking=chk['tracking'],tracking_veto=chk['tracking']['refresh'],
            motion_margin_m=margins['action']['dynamic'],brake_margin_m=margins['brake']['dynamic'],
            guard_margin_m=margins['guard']['dynamic'],margins=margins)
        if stress is not None:
            segment['stress']=stress
        checks.append(dict(motion_ticks=n,index=idx,kind=kind,lead=h,proof=proof,segment=segment,
          progress_m=chk['progress_m'],admissible=chk['allow'],reason=chk['reason'],projected_start=chk['projected_start'],
          projected_end=chk['projected_end'],end_distance=end,end_angle=ang,request_sha=key))
        out['certificate_durations'].append(n)
        if chk['progress_m']>=.005:out['reason']='safety_refusal'
        # Reject at the trial boundary, before ordinary backups, alignment
        # or shortened variants can receive a vetoed sequence.
        if crossing:
            c=checks[-1]
            c['cross_screen']=retain(c)
            if c['admissible']:
                cross_admitted+=1
                reserve['cross_admitted']=cross_admitted
                if not c['cross_screen']:
                    reserve['screen_rejections']=reserve.get('screen_rejections',0)+1
            if not c['cross_screen']:return None
        if not chk['allow']:return None
        return dict(seq=u,idx=idx,check=len(checks)-1,d=end,ang=ang,margin=min(static,dynamic),kind=kind)
    def commit(alt):
        if alt['d']<=.45 and abs(alt['ang'])>.075:
            aligned=[alt]
            for u in align(alt['seq'],alt['ang']):
                if too_late():break
                z=trial(u,alt['idx'],'align')
                if z is not None and z['d']<=.45:aligned.append(z)
            alt=min(aligned,key=lambda z:final_score(z['d'],z['ang']))
        i=alt['check'];c=checks[i]
        if phase=='cross' and c['kind']!='meter':
            assert c.get('cross_screen') and retain(c)
        out.update(reason='forward',commands=alt['seq'].tolist(),proof=c['proof'],selected=alt['idx'],
                   selected_check=i,selected_kind=alt['kind'],planned_delay=c['lead'],terminal_prediction=[alt['d'],alt['ang']])
    if not local:
        for n in DURATIONS:
            if n<=min(limit,len(plan)):
                z=trial(plan[:n],-1,'approach')
                if z:commit(z);break
        return out
    # A preview is an additional check, never an independent motion offer.
    # It includes the chosen first leg, 10 s of retained braking, and the
    # next short command with another complete brake. Debit it within 18.
    def preview(z,n,v,curvature):
        if too_late():return False
        parent=checks[z['check']]
        h=parent['lead'];m=len(z['seq'])
        if m+n>req['remaining'] or m+n+1000>latest_span(t,regular,h):return False
        u=np.tile([v,v*curvature],(n,1))
        chk=review(ctx,public,root,task,u,'motion',h,bounds,family,planning=True,prior=z['seq'])
        proof=chk['proof'];mp=chk['margins'];end,ang=error(chk['projected_end'],goal,yaw)
        mg=min(proof['static_lower_m'],proof['actor_lower_m'])-F
        kind='entry_preview' if phase=='stage' else 'outlet_preview'
        seg=dict(tracking=chk['tracking'],tracking_veto=chk['tracking']['refresh'],
            motion_margin_m=mp['action']['dynamic'],brake_margin_m=mp['brake']['dynamic'],
            guard_margin_m=mp['guard']['dynamic'],margins=mp)
        key=hashlib.sha256(np.ascontiguousarray(np.vstack((z['seq'],np.zeros((1000,2)),u)),dtype='<f8').tobytes()).hexdigest()
        checks.append(dict(motion_ticks=n,index=z['idx'],kind=kind,lead=h,proof=proof,segment=seg,
            prior_check=z['check'],preview_prefix_ticks=m+1000,probe_command=u[0].tolist(),
            progress_m=chk['progress_m'],admissible=chk['allow'],reason=chk['reason'],projected_start=chk['projected_start'],
            projected_end=chk['projected_end'],end_distance=end,end_angle=ang,request_sha=key))
        out['certificate_durations'].append(n)
        parent['preview_check']=len(checks)-1
        return bool(chk['allow'] and mg>=.010)
    def space(z):
        p=checks[z['check']]['projected_end']
        angle=math.remainder(p[2]-yaw,math.tau)
        gap=station-(p[b]-root['body'][b])*(math.cos(yaw),math.sin(yaw))[b]
        rear=-gap-.44*abs(math.cos(angle))-.375*abs(math.sin(angle))-F-.142
        z.update(remain=float(gap),rear=float(rear),offset=float(p[a]-goal[a]))
        checks[z['check']].update(remain=z['remain'],rear=z['rear'],offset=z['offset'])
    selected=None;backups=[]
    for u,r in options:
        if phase=='cross' and cross_admitted>=MAX_ADMITTED_CROSSINGS:break
        if too_late():break
        if len(u)>limit:continue
        z=trial(u,r['index'],phase)
        if z is None:continue
        if phase=='stage':
            space(z)
            z['continued']=preview(z,80,.0105,0.)
            backups.append(z)
            if z['continued'] and 1.005<=z['remain']<=1.17 and z['margin']>=.035:
                selected=z;break
            if len(backups)>=3:break
            continue
        if phase=='cross':
            space(z)
            suspect=(z['rear']<.003 or abs(z['offset'])>.765 or abs(z['ang'])>.43)
            if suspect:
                # Never execute the probe. A future real decision must plan
                # and certify again, including a fresh observation and brake.
                nxt=sol.tape(r['x'],r['legs'])[len(u)]
                ok=preview(z,400,float(nxt[0]),float(nxt[1]/nxt[0]))
                if not ok or z['rear']<-.010 or abs(z['offset'])>.83:continue
            selected=z;break
        backups.append(z)
        if phase=='exit' and z['d']<.62 and (z['d']>.40 or abs(z['ang'])>.115) and len(backups)<3:continue
        if z['margin']<.010 and len(backups)<2:continue
        selected=z;break
    if backups:
        if phase=='exit':selected=min(backups,key=lambda z:final_score(z['d'],z['ang']))
        elif phase=='stage' and selected is None:
            selected=min(backups,key=lambda z:(not z['continued'],z['remain']<.990,
                        abs(z['remain']-1.065)+2*max(0.,.055-z['margin'])))
        elif selected is None:selected=backups[0]
    if selected is None and phase=='cross' and not too_late():
        # The projection is used to set the request, never to waive the 5 mm
        # test. Reserve the entire 10 mm extra on the subsequent certificate.
        q=reserve['predicted_state']
        ray=math.atan2(goal[1]-q[1],goal[0]-q[0])
        con=max(.60,math.cos(q[2]-ray))
        base,guide=sol.timing_guide(args,bounds)
        side=1 if q[a]-base+.62*(math.cos(q[2]),math.sin(q[2]))[a]>=0 else -1
        # Match the next decision's likely crossing centre to an open side.
        tt=grid((spent()+.31)*(1+util)+1.25+max(.08,meta['snapshot_s']))+550+round(1000*station)
        opts=[]
        for n in (80,160,400):
            vv=float(np.clip(.00835/(n*.01*con),.005,.018))
            if n>limit or station-vv*n*.01<.885:continue
            opp=side*(base-guide[min(4300,tt+n)])
            score=opp-1.9*vv*n*.01-(.022 if n==80 else 0.)
            if station<1.02:score-=4.*vv*n*.01
            opts.append((float(score),n,vv))
        steer=float(np.clip(math.remainder(yaw-q[2],math.tau)*1.15,-.32,.32))
        reserve['meter_choices']=sorted(opts,reverse=True)
        for score,n,vv in sorted(opts,reverse=True):
            if too_late():break
            z=trial(np.tile([vv,0.],(n,1)),-2,'meter')
            if z and z['margin']>=.010:selected=z;break
        if selected is None and not too_late():
            for k in (steer,-steer):
                if 80>limit or station-.00835/con<.885:continue
                vv=.00835/(.8*con)
                z=trial(np.tile([vv,k*vv],(80,1)),-2,'meter')
                if z and z['margin']>=.010:selected=z;break
    if selected is None and phase=='exit':
        from s2_order import exit_prefixes
        for prefix,idx in exit_prefixes(options,limit):
            if too_late():break
            z=trial(prefix,idx,'shorten')
            if z is not None:
                selected=z;break
    elif selected is None:
        for n in (1600,800,400,160,80):
            if n>limit:continue
            for u,r in options:
                if too_late():break
                if n>=len(u):continue
                z=trial(u[:n],r['index'],'shorten')
                if z is not None:
                    if phase=='cross':
                        space(z)
                        if z['rear']<0 or abs(z['offset'])>.80:continue
                    selected=z;break
            if selected is not None or too_late():break
    if selected is not None:commit(selected)
    return out

def main():
    obj=json.load(sys.stdin)
    assert set(obj)=={'req','meta'}
    ans=run(obj['req'],entry.contracts(),obj['meta'])
    print(json.dumps(ans,allow_nan=False,separators=(',',':')))
if __name__=='__main__':main()
