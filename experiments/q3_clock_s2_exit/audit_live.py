"""Read the actual tape and independently rebuild each candidate and delayed release."""
import math,hashlib
import numpy as np
from clock_rules import STOP,CAP,GUARD
from release_review import extend,review
from experiments.v2855_confirmation_offline_runtime_adapters.budget import PREDICTION_FLOOR_M as F
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.audit import actor_xy

def check_preview(c,tests,result,ctx,public,root,task,bounds,family):
    j=c['prior_check'];a=tests[j]
    assert j<a['preview_check'] and c is tests[a['preview_check']] and a['admissible']
    assert c['lead']==a['lead'] and c['index']==a['index']
    assert (a['kind'],c['kind'],c['motion_ticks']) in (('stage','entry_preview',80),('cross','outlet_preview',400))
    assert a['motion_ticks']+1000==c['preview_prefix_ticks']
    opt=next(z for z in result['candidates'] if z['index']==a['index'])
    v=opt['x'][0]*.1;m=opt['legs'][0]
    assert m==a['motion_ticks'] and m%4==0
    tape=np.repeat([[v,v*f/1.32] for f in opt['x'][1:5]],m//4,axis=0)
    def sha(u):return hashlib.sha256(np.ascontiguousarray(u,dtype='<f8').tobytes()).hexdigest()
    assert sha(tape)==a['request_sha']
    v,w=c['probe_command']
    assert .005<=v<=.1 and abs(w)<=v/1.32+1.e-12
    u=np.tile([v,w],(c['motion_ticks'],1))
    assert c['request_sha']==sha(np.vstack((tape,np.zeros((1000,2)),u)))
    z=review(ctx,public,root,task,u,'motion',c['lead'],bounds,family,planning=True,prior=tape)
    assert z['proof']==c['proof'] and z['allow']==c['admissible'] and z['progress_m']==c['progress_m']
    assert z['tracking']==c['segment']['tracking'] and z['margins']==c['segment']['margins']
    assert z['projected_start']==c['projected_start'] and z['projected_end']==c['projected_end']

def check_whole(tr,nticks,proof):
    # Rebuild the pre-existing heuristic and independently require it to hold.
    w=.5*tr['travel']*math.sin(.15)*min(1.,tr['absolute_turn'])
    assert abs(tr['allowance']-w)<1.e-12
    reserve=proof['static_lower_m']-.15
    assert abs(tr['static_spare']-reserve)<1.e-12
    flag=nticks>800 and reserve<w
    assert tr['whole_veto']==flag and tr['refresh']==(flag or tr['side_decision'])

def check(events,commands,forecast,histories,ctx,public,task,roots,family,actor,scans,box_hash):
    active=STOP; regular=waits=calls=delay=nd=prefix=0
    choices={};holds={};done=set();decisions={};failed=None;all_slack=math.inf
    def zeros(a,b):
        assert 0<=a<=b<=len(commands) and all(c[1:3]==[0.,0.] for c in commands[a:b])
    zeros(0,STOP)
    for item in events:
        kind=item['kind']
        if kind=='measured_root':
            o=item['origin'];t=o['native_tick']
            assert t%5==0 and item['packet']==scans[t//5]
            assert np.allclose(o['body'][:2],item['packet']['xy'],rtol=0,atol=1e-6)
            assert abs(math.remainder(o['body'][2]-item['packet']['yaw'],math.tau))<1e-5
        if kind=='worker_result':
            mode,result,t=item['mode'],item['result'],item['tick']
            assert failed is None and t==(0 if mode=='prefix' else active)
            assert (t,mode) not in done
            done.add((t,mode))
            bounds=forecast(t,mode,result['forecast'])
            tests=result['certificates'] if mode=='candidate' else [dict(proof=result['proof'],motion_ticks=0,lead=0)]
            for c in tests:
                p=c['proof'];duration=c['motion_ticks'];h=c['lead']
                n=p['predicted_steps']+1
                preview=c.get('preview_prefix_ticks',0)
                if preview:
                    assert mode=='candidate' and t+h+duration+preview+STOP<=CAP and regular+duration+preview-1000<=24000
                    check_preview(c,tests,result,ctx,public,roots[t],task,bounds,family)
                assert p['native']==t and (n==h+duration+preview+STOP+1 or mode in ('prefix','wait'))
                lo,hi=(extend(bounds,n,family) if mode=='candidate' else tuple(v[:n] for v in bounds))
                assert p['actor_box_low_sha256']==box_hash(lo) and p['actor_box_high_sha256']==box_hash(hi)
                if p['admitted']:
                    assert p['legal'] and p['stopped'] and p['gear_sign_valid'] and min(p['static_lower_m'],p['actor_lower_m'])>=F
                if mode=='candidate':
                    assert h%5==0 and 105<=h<STOP and t+h+duration+STOP<=CAP
                    assert duration in (2100,1600,800,400,160,80,5) and duration+regular<=24000
                    check_whole(c['segment']['tracking'],h+duration+preview,p)
                    assert bool(c['admissible'])==(bool(p['admitted']) and not c['segment']['tracking']['refresh'] and c['progress_m']>=.005)
                    if n>4301:
                        truth=np.asarray([actor_xy(actor,scans[t//5]['time']+j*.01) for j in range(4301,n)])
                        all_slack=min(all_slack,float((truth-lo[4301:]).min()),float((hi[4301:]-truth).min()))
                        assert all_slack>=-1e-7
            if mode=='prefix':
                prefix+=1
                assert result['proof']['admitted'] and result['proof']['predicted_steps']==2*STOP
            if mode=='hold':holds[t]=result['proof']
            if mode=='candidate':
                assert 0<=result['solver_calls']<=1 and len(tests)<=18
                import os
                method=os.environ['PHASE_PROPOSAL_ARM']
                flags=result['reserve']
                assert flags['arm']==method and method in ('full','shooting','ablated')
                assert flags['stage_ranking'] is (method!='shooting')
                assert flags['stage_residuals'] is (method=='full')
                calls+=result['solver_calls'];decisions[t]=result
                assert result['certificate_durations']==[r['motion_ticks'] for r in tests]
                if result['planner']=='offset':
                    candidates=result['candidates']
                    assert len(candidates)==len({z['init_key'] for z in candidates})==12
                    assert all(0<z['primary_calls'][0]<=14 and 0<z['primary_calls'][1]<=6 for z in candidates)
                    assert all(all(.05-1e-9<=v<=1+1e-9 for v in z['x'][::5]) for z in candidates)
                    assert sum(sum(z['all_calls']) for z in candidates)==result['effort']['objective']
                    import k2_solver as sol
                    assert [z['index'] for z in candidates]==flags['order']
                    assert candidates==sorted(candidates,key=sol.direct_rank if method=='shooting' else sol.rank)
                    assert all(all(abs(v)<=.999+1e-9 for i,v in enumerate(z['x']) if i%5) for z in candidates)
                # Check every crossing, including unselected and derived
                # actions. No call to the planner's retain() predicate here.
                is_cross=result['reserve'].get('phase')=='cross'
                if is_cross:
                    attempts=[a for a in tests if a['kind'] in ('cross','align','shorten')]
                    eligible=0;rejected=0
                    for attempt in attempts:
                        segment=attempt['segment']
                        expected=bool(attempt['admissible'] and segment['stress']['allow'] and
                            segment['margins']['action']['dynamic']>=.005)
                        assert expected==attempt['cross_screen']
                        if attempt['admissible']:
                            eligible+=1
                            if not expected:rejected+=1
                    assert eligible==result['reserve'].get('cross_admitted',0)<=6
                    assert rejected==result['reserve'].get('screen_rejections',0)
                if result['commands'] is not None:
                    seq=result['commands']
                    assert len(seq) in (2100,1600,800,400,160,80,5)
                    j=result['selected_check'];c=tests[j];h=c['lead']
                    assert 'prior_check' not in c and not c['kind'].endswith('_preview')
                    if c['kind']=='meter':assert min(c['proof']['static_lower_m'],c['proof']['actor_lower_m'])-F>=.010
                    assert c['admissible'] and result['planned_delay']==h and c['proof']==result['proof']
                    assert all(.005<=v<=.1 and abs(w)<=v/1.32+1e-12 for v,w in seq)
                    assert c['request_sha']==hashlib.sha256(np.ascontiguousarray(seq,dtype='<f8').tobytes()).hexdigest()
                    stress=None
                    if is_cross and c['kind']!='meter':
                        assert c['kind'] in ('cross','align','shorten') and c['cross_screen']
                        assert c['segment']['margins']['action']['dynamic']>=.005
                        from k2_envelope import trimmed_union
                        stress,diagnosis=trimmed_union(bounds,histories[t],float(roots[t]['sim_time']),family)
                        assert diagnosis==result['reserve']['stress_prefilter']
                    v=review(ctx,public,roots[t],task,np.asarray(seq),'motion',h,bounds,family,planning=True,stress_box=stress)
                    if stress is not None:
                        assert v['stress']['allow'] and v['stress']==c['segment']['stress']
                    assert v['allow'] and v['proof']==c['proof'] and v['tracking']==c['segment']['tracking']
                    assert v['projected_start']==c['projected_start'] and v['projected_end']==c['projected_end']
                    assert v['margins']==c['segment']['margins'] and v['progress_m']==c['progress_m']
                    choices[t]=('motion',seq)
            if mode=='wait' and result['proof']['admitted']:
                assert t not in choices and regular==0 and waits<4 and result['proof']['predicted_steps']==2700
                choices[t]=('wait',[[0.,0.]]*500)
        if kind=='standalone':assert item['tick']==active and holds[active]==item['proof']
        if kind=='clock_step':
            nd+=1
            t=item['tick'];d=item['delay'];g=item['guard']
            assert failed is None and t==active and item['number']==nd and t in holds and nd<=24
            assert 0<item['hold_s']<=item['planner_s']<60 and d==5*math.ceil(20*item['planner_s'])
            action,seq=choices.get(t,('none',[]))
            assert item['duration']==len(seq) and item['action']==action
            if action!='none': assert holds[t]['admitted']
            if action!='none' and d<STOP:
                ft=t+d
                assert item['refresh_tick']==ft and ft in roots
                zeros(t,ft)
                b=forecast(ft,'review',item['forecast'])
                assert 0<=item['ingest_s']<=item['refresh_s'] and g==5*math.ceil(20*item['ingest_s'])+GUARD
            else: assert g==0 and item['refresh_tick'] is None
            if action=='none':
                expected=item['planner_exit']
                assert expected in ('standalone_refused','predicted_terminal_pose','no_admitted_motion','motion_budget','candidate_check_cap','candidate_dispatch_cutoff','candidate_no_fitting_span','remaining_horizon')
                assert (expected=='standalone_refused')==(not holds[t]['admitted'])
                if expected=='no_admitted_motion':assert t in decisions and decisions[t]['commands'] is None
            elif d>=STOP:expected='planner_brake_exhausted'
            elif d+g>=STOP:expected='refresh_brake_exhausted'
            elif t+d+g+len(seq)+STOP>CAP:expected='physical_horizon'
            else:
                recomputed=review(ctx,public,roots[ft],task,np.asarray(seq),action,g,b,family)
                check_whole(recomputed['tracking'],g+len(seq),recomputed['proof'])
                assert recomputed==item['review']
                n=g+len(seq)+STOP+1
                lo,hi=extend(b,n,family)
                truth=np.asarray([actor_xy(actor,scans[ft//5]['time']+step*.01) for step in range(n)])
                all_slack=min(all_slack,float((truth-lo).min()),float((hi-truth).min()))
                assert all_slack>=-1e-7
                expected=('review_deadline' if item['refresh_s']>g*.01 else
                          'release' if recomputed['allow'] else recomputed['reason'])
            assert item['outcome']==expected
            if expected!='release':
                failed=expected
                assert 'release_tick' not in item
            else:
                start=t+d+g;end=start+len(seq)
                assert start==item['release_tick'] and end==item['end_tick']
                assert t<ft<start<t+STOP and start>=t+100*(item['planner_s']+item['refresh_s'])-1e-8
                zeros(t,start)
                assert [c[1:3] for c in commands[start:end]]==seq
                if action=='motion':regular+=len(seq)
                else:waits+=1
                delay+=d+g;active=end
    assert prefix==1 and nd==len(holds)==events[-1]['decisions'] and regular<=24000 and waits<=4
    assert active+STOP==len(commands)==2*STOP+regular+waits*500+delay<=CAP
    assert events[-1]['charged_delay_ticks']==delay
    assert (failed and failed==events[-1]['termination']) or (not failed and nd==24 and events[-1]['termination']=='decision_budget')
    zeros(active,len(commands))
    return regular,waits,calls,all_slack

def check_observer(events,n,scans,snaps):
    blocks=[e for e in events if e['kind']=='observer_run']
    end=0;f=0;seen=0;tot=0;late=0;peak=0;debt={}
    for row in blocks:
        assert row['tick']==end and row['end']<=n and row['end']>end
        if row is blocks[-1]:
            last=next(z for z in reversed(events) if z['kind']=='clock_step')
            busy=0 if last['outcome']=='release' else (5*math.ceil(20*last['refresh_s']) if last['refresh_tick'] is not None else last['delay'])
            assert row['busy_until']==min(row['end'],row['tick']+busy)
        else:assert row['busy_until']==(row['end'] if row['blocked'] else row['tick'])
        block=row['busy_until']*10_000_000
        for ns in row['service_ns']:
            i=5*seen
            assert type(ns) is int and ns>0 and i==scans[seen]['native_tick']
            f=max(i*10_000_000,f,block)+ns
            peak=max(peak,f-i*10_000_000)
            late+=int(f-i*10_000_000>50_000_000)
            seen+=1;tot+=ns
        end=row['end']
        assert seen==row['count']==end//5+1 and row['finish_ns']==f
        assert abs(row['queued_s']-(f-end*10_000_000)*1e-9)<1e-10
        debt[end]=row['queued_s']
    assert end==n and seen==len(scans)==events[-1]['observer_packets'] and tot==events[-1]['observer_wall_ns']
    assert blocks[0]['end']==STOP and not blocks[0]['blocked']
    bi=1
    for e in events:
        if e['kind']!='clock_step':continue
        t=e['tick'];ft=e['refresh_tick']
        assert debt[t]==e['initial_debt']==snaps[t]['observer_debt']
        assert e['initial_debt']+snaps[t]['seconds']<=e['hold_s']+1e-7
        if ft is not None:
            assert debt[ft]==e['refresh_debt']==snaps[ft]['observer_debt']
            assert e['refresh_debt']+snaps[ft]['seconds']<=e['ingest_s']+1e-7
            assert blocks[bi]['end']==ft and blocks[bi]['blocked'];bi+=1
        if e['outcome']=='release':
            assert blocks[bi]['end']==e['release_tick'] and blocks[bi]['blocked'];bi+=1
            assert blocks[bi]['end']==e['end_tick'] and not blocks[bi]['blocked'];bi+=1
    assert len(blocks)==bi+1 and not blocks[-1]['blocked']
    return dict(count=seen,wall_ns=tot,age_over_50ms=late,peak_age_ns=peak,windows=len(snaps))
