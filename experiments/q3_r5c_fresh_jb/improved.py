import os
os.environ.update(MUJOCO_GL='osmesa',PYOPENGL_PLATFORM='osmesa',LIBGL_ALWAYS_SOFTWARE='1',GALLIUM_DRIVER='llvmpipe',LP_NUM_THREADS='1',MESA_GLTHREAD='false',MESA_SHADER_CACHE_DISABLE='true')
import mujoco as mj
from mujoco.rendering.classic.gl_context import GLContext
assert GLContext.__module__=='mujoco.osmesa' and hasattr(mj,'Renderer')
"""Solve and certify using only the current public request and causal history."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe")]
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget, STOP_TICKS
from experiments.v2855_confirmation_offline_runtime_adapters.dwa import forward_query
from experiments.v2870_confirmation_g2_dynamic_inputs.forecast import dynamic_proof, forecast, public_bounds
from experiments.v2887_confirmation_g3_candidate_selection.select_candidate import choose
from experiments.v2870_confirmation_g2_dynamic_inputs.forecast import family_prior
from experiments.v3282b_causal_corridor.corridor import derive
import math


def native_proposal(method, runner, driver, fixed, public, origin, packet, route, source, out):
    if method in ("RP-CCR", "RP-CCR-AXIS"):
        proposed = entry.bind("v2669_vertical_rpccr_production_entry")
        library = proposed.library(proposed.PROPOSER)
        initial = fixed.rpccr_pose.initial(origin)
        initial["state"][4] = origin["lateral_m_s"]
        state = np.ascontiguousarray(initial["state"], dtype=np.float64)
        memory = np.r_[initial["last_ctrl"], initial["integral"]]
        import rpccr_planner

        parameters = rpccr_planner.PARAMETERS
        values = np.asarray([parameters["gain_a"], parameters["steering_rate_b"], *parameters["steering_discrete"],
                             *parameters["speed_discrete"], *parameters["lateral_discrete"],
                             parameters["curvature_speed_coefficient"]])
        return proposed.propose(library, public, route, origin, state, memory, np.asarray(public["limits"]),
                                np.asarray(public["slew_per_second"]), values)
    candidate = entry.bind("v2644_staggered_signed_native_entry")
    view = SimpleNamespace(body=lambda: tuple(origin["body"]), scan=lambda: packet,
                           count=origin["native_tick"])
    if method == "DWA":
        reference = entry.load(ROOT / "experiments/v1676_dwa_bounded_proposal/reference.py", "g3_frozen_dwa")
        config = ROOT / entry.inputs.DWA_CONFIG
        return forward_query(candidate, reference, config, source[entry.inputs.DWA_CONFIG],
                             source, view, {"leg": route["path"]})
    if method != "RPP":
        raise ValueError("MPPI proposals arrive from the persistent episode peer")
    candidate.GRID = out / "INPUTS"
    steering = np.zeros(10)
    steering[[7, 9]] = origin["steering"]["position"]
    memory = origin["controller_memory"]
    view.d = SimpleNamespace(time=packet["time"], qpos=steering)
    view.adapter = SimpleNamespace(last=np.asarray(memory["last_ctrl"]), integral=memory["integral"])
    view.out = out / "drive/PUBLIC_SOLVER"
    available = {**route, "leg": route["path"]}
    return candidate.rpp(driver, view, available, {}, view.out)


def verify_request(request):
    expected = {"advice","window","mode", "public", "origin", "history", "method", "dynamic", "wall_seconds"}
    mode = request["mode"]
    extra = {"count"} if mode in ("prefix", "hold", "wait") else {"route", "remaining", "reply", "source", "out"}
    if mode not in ("prefix", "hold", "wait", "candidate") or set(request) != expected | extra:
        raise ValueError("Unexpected G3 decision fields")
    assert set(request["public"]) == {"known", "actuator_ids", "limits", "slew_per_second", "dt"}
    assert set(request["public"]["known"]) == {"layout_id", "known_rectangles", "known_circles"}
    origin, history = request["origin"], request["history"]
    if (not history or origin["native_tick"] != history[-1]["native_tick"]
            or set(history[-1]) != {"native_tick", "time", "xy", "yaw", "ranges"}
            or origin["sim_time"] != history[-1]["time"]):
        raise ValueError("Measured root and latest causal packet differ")
    if mode == "candidate":
        assert set(request["route"]) == {"path", "goal_xy", "goal_yaw"}
    return mode


def main():
    request = json.load(sys.stdin)
    mode = verify_request(request)
    timer = DecisionBudget(seconds=request["wall_seconds"])
    runner, driver, fixed, policy = entry.contracts()
    public, origin, history = (request[key] for key in ("public", "origin", "history"))
    method, dynamic = request["method"], request["dynamic"]
    forecast_mode, bounds = None, None
    if dynamic:
        if mode == "prefix":
            forecast_mode, bounds = "public_strip", public_bounds(public, request["count"])
        else:
            window=request['window']
            assert origin['native_tick']==window['tick']
            forecast_mode=window['name']
            base,bounds=[tuple(np.asarray(a) for a in window[k]) for k in ('base','bounds')]
            for lb,ub in (base,bounds):
                assert lb.shape==ub.shape==(4301,2) and (lb<=ub).all()
            assert (bounds[0]>=base[0]).all() and (bounds[1]<=base[1]).all()
    from local_margin import tracking, align, clocks, error, final_score
    variant=os.environ['PHASE_LOCAL_ARM']
    latest_segment = {}

    def certify(commands, budget):
        budget.remaining()
        proof, poses = entry.certify(runner, fixed, policy, public, origin, commands)
        static_proof=proof
        if dynamic:
            proof = dynamic_proof(runner, policy, public, proof, poses, bounds)
        latest_segment.clear()
        if mode == "candidate":
            risk=tracking(commands[:-STOP_TICKS],proof,poses,runner,policy,public,variant)
            veto=proof['admitted'] and risk['refresh']
            latest_segment.update(tracking=risk,tracking_veto=veto)
            if veto:proof=dict(proof,admitted=False)
            old_gate=dynamic_proof(runner,policy,public,static_proof,poses,base)
            latest_segment.update(old_actor_m=old_gate['actor_lower_m'],old_admitted=old_gate['admitted'])
            n = len(commands) - STOP_TICKS
            lo, hi = (a[:len(poses)] for a in bounds)
            clearance = policy.motion_tracker.paired_rectangle_clearance(
                policy.Gate(public).footprint, poses, (lo + hi) / 2, (hi - lo) / 2
            ) - runner.committed.shared.PADDING
            assert float(clearance.min()) == proof["actor_lower_m"]
            bad = np.flatnonzero(clearance < runner.committed.FLOOR)
            first = int(bad[0]) if len(bad) else None
            latest_segment.update(actor_min_offset=int(np.argmin(clearance[:n+1])),
                motion_margin_m=float(clearance[:n+1].min() - runner.committed.FLOOR),
                brake_margin_m=float(clearance[n:].min() - runner.committed.FLOOR),
                first_bad_offset=first, first_bad_stage=None if first is None else ("motion" if first <= n else "brake"),
                first_bad_margin_m=None if first is None else float(clearance[first] - runner.committed.FLOOR))
        budget.remaining()
        return proof, poses[-1].tolist()

    if mode == "candidate":
        prior=family_prior(public)
        b=1-prior['moving_axis']
        yaw=request['route']['goal_yaw']
        station=((bounds[0][0,b]+bounds[1][0,b])/2-origin['body'][b])*(math.cos(yaw),math.sin(yaw))[b]
        use_offset=station<=2.55
        reply = request["reply"]
        if not use_offset and method != "MPPI":
            if reply is not None:
                raise ValueError("Native reply must come from the bound worker")
            out = Path(request["out"])
            if out.parent != ROOT / "runs":
                raise ValueError("Candidate run escaped the Phase output directory")
            reply = native_proposal(method, runner, driver, fixed, public, origin, history[-1],
                                    request["route"], request["source"], out)
        checks = []
        def emit_check(row):
            assert mode=='candidate'
            required={'tracking','tracking_veto','motion_margin_m','brake_margin_m','old_admitted'}
            assert required <= set(latest_segment)
            assert not row['proof']['admitted'] or not latest_segment['tracking']['refresh']
            checks.append(dict(row, segment=dict(latest_segment)))
        if use_offset:
            from transit import search, tape
            args={**request,'family':prior['family']}
            from generate import intents,geometric
            signal=request['advice']
            if signal is None:signal=geometric(origin['body'],request['route']['goal_xy'])
            args['intents']=intents(*signal)
            candidates,elapsed=search(args,bounds,(runner,driver,fixed,policy),terminal=station<=1.25)
            goal=request['route']['goal_xy']
            assessment=dict(source='geometric',order=[x['index'] for x in candidates],search_seconds=elapsed)
            dist=math.dist(origin['body'][:2],goal)
            result=dict(reason='bounded_nonarrival',solver_calls=1,certificate_durations=[],proof=None,
                        commands=None,native_reply=None,certificates=checks,planner='offset',
                        reserve=assessment,candidates=candidates,station_m=float(station))
            seen=set()
            timing=[]
            from experiments.q3_r5c_fresh_jb import outlet
            assert Path(outlet.__file__).resolve()==HERE/'outlet.py'
            offsets={}
            def test(u,row,kind,drift,shortened=False,factor=None):
                proof,pose=certify(np.vstack((u,np.zeros((STOP_TICKS,2)))),timer)
                end,angle=error(pose,goal,yaw)
                offsets[id(proof)]=outlet.lateral(pose,goal,yaw)
                delta=dist-end
                result['certificate_durations'].append(len(u))
                emit_check(dict(motion_ticks=len(u),progress_m=delta,proof=proof,index=row['index'],
                    heading_disagreement=drift,shortened=shortened,kind=kind,factor=factor,
                    end_distance=end,end_angle=angle))
                if delta>=.005:result['reason']='safety_refusal'
                if not proof['admitted'] or delta<.005:return None
                return (u,proof,end,angle,kind,row['index'])
            def commit(chosen):
                u,proof,end,angle,kind,idx=chosen
                if kind in ('cross','cross_trim','fine_trim','tail_turn') and len(u)==2100 and end>.45:
                    y=offsets[id(proof)]
                    floor=runner.committed.FLOOR
                    static=proof['static_lower_m']-floor
                    dynamic=proof['actor_lower_m']-floor
                    # Before reversing, try to widen the braking corridor if
                    # both existing spare margins are tight. Do not intervene
                    # again after a completed recovery.
                    if outlet.needs_correction(state,static,dynamic):
                        base=outlet.score(y,angle,static,dynamic)
                        best=base
                        for trial,meta in outlet.alternatives(u,y):
                            if len(checks)>=80:break
                            opt=test(trial,{'index':idx},'outlet_turn',None,False,meta)
                            if opt is None or abs(opt[3])>=.65:continue
                            dy=offsets[id(opt[1])]
                            ds=opt[1]['static_lower_m']-floor
                            dd=opt[1]['actor_lower_m']-floor
                            score=outlet.score(dy,opt[3],ds,dd)
                            if score<min(base-.010,best) and dd>=min(.008,dynamic):
                                best=score
                                chosen=opt
                        assessment['outlet']={'prior':base,'chosen':best,'lateral':y}
                        u,proof,end,angle,kind,idx=chosen
                if variant!='no_align' and end<=.45 and abs(angle)>.075:
                    options=[chosen]
                    for q in align(u,angle):
                        if len(checks)>=84:break
                        alt=test(q,{'index':idx},'align',None)
                        if alt is not None and alt[2]<=.45:options.append(alt)
                    u,proof,end,angle,kind,idx=min(options,key=lambda z:final_score(z[2],z[3]))
                result.update(reason='forward',proof=proof,commands=u.tolist(),selected=idx,
                              selected_kind=kind,terminal_prediction=[end,angle])
            # Prefer a timed entry with a usable lateral offset. Confirm the crossing
            # only at the next measured state. Every probe consumes a certificate.
            ready=[];reserve=[]
            phase=candidates[0]['mode']
            from reentry_rule import early,pulse_grid,pulse,buffer_candidate,tail_candidates
            policy_arm=os.environ['Q3_REENTRY_ARM']
            state=os.environ['Q3_REENTRY_STATE']
            grid=pulse_grid(state,os.environ['Q3_REENTRY_ARM'])
            assessment['reentry_state']=state
            if phase=='stage' and station>1.46 and request['remaining']>=800:
                r0=candidates[0]
                # With a poorly observed suffix, keep enough distance to steer
                # either way. Low cruise speed is also a guard against stalling.
                observed=forecast_mode!='joint_public_strip'
                unpromising=(r0['dynamic']<-.130 and r0['opportunity']<.45)
                assessment['weak_window']=early(state,r0)
                unsure=not observed or unpromising or r0['opportunity']<.085 or assessment['weak_window']
                speed=abs(float(origin['body'][3]))
                assessment['early_refresh']=dict(observed=observed,weak=unsure,speed=speed)
                if unsure and (speed>.030 or speed<.004):
                    for span in (800,400):
                        t=np.arange(span)*.01
                        v=np.clip(speed-.055*t,.016,.10)
                        if station-.01*v.sum()<1.40:continue
                        u=np.column_stack((v,np.zeros(span)))
                        alt=test(u,{'index':-2},'observe',None,True)
                        if alt is not None and min(alt[1]['static_lower_m'],alt[1]['actor_lower_m'])>=runner.committed.FLOOR+.035:
                            commit(alt);break
            for rank,row in enumerate(candidates):
                if result['commands'] is not None:break
                n=row['legs'][0]
                if n>request['remaining']:continue
                u=tape(row['x'],row['legs'])[:n]
                route_kind=row['mode']
                assert mode=='candidate' and route_kind==phase
                alt=test(u,row,route_kind,None)
                if alt is None:continue
                slack=min(alt[1]['static_lower_m'],alt[1]['actor_lower_m'])-runner.committed.FLOOR
                end,ang=alt[2:4]
                if route_kind=='exit':
                    if end<.35 and abs(ang)<.061 and slack>.008:
                        ready=[(0,alt)];break
                    score=max(end/.45,abs(ang)/.15)+.15*abs(ang)+max(0,.018-slack)*8
                    ready.append((score,alt))
                    if len(ready)>=4 and end>.65:break
                elif route_kind=='stage':
                    if .94<=row['remain']<=1.20 and abs(ang)<.46 and slack>=.016:
                        proposed=buffer_candidate(policy_arm,state,station,row,u)
                        if proposed is not None:
                            v,ratio=proposed
                            q=test(v,row,'stage_buffer',None,False,ratio)
                            if q is not None and abs(q[3])<.46 and min(q[1]['static_lower_m'],q[1]['actor_lower_m'])>=runner.committed.FLOOR+.016:
                                alt=q
                        ready=[(0,alt)];break
                    reserve.append((abs(ang)+3*abs(row['remain']-1.05)-2*min(.08,slack),alt))
                elif route_kind=='cross':
                    if row['exit_depth']>=.76 and abs(row['outlet_offset'])<.83 and abs(ang)<.65:
                        score=abs(row['outlet_offset'])*.34+abs(ang)*.21-1.8*min(.10,slack)+.006*rank
                        if slack>=.008:ready.append((score,alt))
                        else:reserve.append((score,alt))
                        if len(ready)>=3:break
            if ready:
                winner=min(ready,key=lambda item:item[0])[1]
                # Refresh on a braking approach before using up the last steering length.
                delta_model=math.remainder(winner[3]-(origin['body'][2]-yaw),math.tau)
                turn_gap=abs(math.remainder(float(winner[0][:,1].sum()*.01)-delta_model,math.tau))
                assessment['exit_turn_gap']=turn_gap
                if phase=='exit' and winner[2]<=.45 and (abs(winner[3])>.085 or turn_gap>.355) and len(winner[0])>=1600:
                    for span in (1600,800,400):
                        if span>=len(winner[0]):continue
                        q=test(winner[0][:span],{'index':winner[5]},'align_early',None,True)
                        if q is not None and q[2]>.47:
                            winner=q;break
                commit(winner)
            elif phase=='stage' and reserve:
                commit(min(reserve,key=lambda pair:pair[0])[1])
            elif phase=='cross' and reserve:
                commit(min(reserve,key=lambda pair:pair[0])[1])
            if result['commands'] is None and phase=='cross' and request['remaining']>=2100:
                # Correct near misses using signed curvature pulses without
                # changing the speed tape. Each pulse is charged and checked.
                tried=[r for r in checks if r['kind']=='cross']
                def margin(r):
                    return min(r['proof']['static_lower_m'],r['proof']['actor_lower_m'])-runner.committed.FLOOR
                parents=sorted(tried,key=margin,reverse=True)[:3]
                repaired=[]
                for parent in parents:
                    if margin(parent)<-.105:break
                    row=next(r for r in candidates if r['index']==parent['index'])
                    u=tape(row['x'],row['legs'])[:2100]
                    assert len(u)==2100 and row['legs'][0]==2100
                    for strength in (.075,-.075,.18,-.18,.32,-.32):
                        turn=np.repeat([1.,.40,-.92,-.72],525)*strength
                        q=u.copy()
                        limit=q[:,0]/1.32
                        q[:,1]=np.clip(q[:,1]+turn*limit,-limit,limit)
                        alt=test(q,row,'cross_trim',None,False,strength)
                        if alt is not None and abs(alt[3])<.68:
                            spare=min(alt[1]['static_lower_m'],alt[1]['actor_lower_m'])-runner.committed.FLOOR
                            repaired.append((.26*abs(alt[3])+.12*alt[2]-1.8*min(.08,spare),alt))
                    if repaired:break
                if not repaired and grid:
                    # Leave room for all 12 original meter probes, and consume
                    # only the uncommitted share of the 84-probe hard cap.
                    for parent in parents:
                        if margin(parent)<-.105:break
                        row=next(r for r in candidates if r['index']==parent['index'])
                        u=tape(row['x'],row['legs'])[:2100]
                        for strength in grid:
                            if len(checks)>=72:break
                            alt=test(pulse(u,strength),row,'fine_trim',None,False,strength)
                            if alt is not None and abs(alt[3])<.68:
                                spare=min(alt[1]['static_lower_m'],alt[1]['actor_lower_m'])-runner.committed.FLOOR
                                repaired.append((.26*abs(alt[3])+.12*alt[2]-1.8*min(.08,spare),alt))
                if not repaired and grid and policy_arm=='tail':
                    def reconstruct(cert):
                        row=next(r for r in candidates if r['index']==cert['index'])
                        return pulse(tape(row['x'],row['legs'])[:2100],cert['factor'])
                    for parent,q,meta in tail_candidates(checks,reconstruct):
                        if len(checks)>=72:break
                        alt=test(q,parent,'tail_turn',None,False,meta)
                        if alt is not None and abs(alt[3])<.68:
                            spare=min(alt[1]['static_lower_m'],alt[1]['actor_lower_m'])-runner.committed.FLOOR
                            repaired.append((.26*abs(alt[3])+.12*alt[2]-1.8*min(.08,spare),alt))
                if repaired:commit(min(repaired,key=lambda z:z[0])[1])
            if result['commands'] is None and phase=='cross':
                # Preserve steering and braking room with a slew-compatible ramp.
                speed=max(.005,min(.10,abs(float(origin['body'][3]))))
                for span in (800,400,160,80):
                    if span>request['remaining']:continue
                    t=np.arange(span)*.01
                    v=np.maximum(.006,speed-.055*t)
                    if station-.01*v.sum()<.897:continue
                    for steer in (0.,-.55,.55):
                        q=np.column_stack((v,v*steer/1.32))
                        alt=test(q,{'index':-1},'meter_ramp',None)
                        if alt is not None and alt[1]['actor_lower_m']>=runner.committed.FLOOR+.010:
                            commit(alt);break
                    if result['commands'] is not None:break
            if result['commands'] is None:
                for span in (1600,800,400,160,80):
                    for row in candidates:
                        if len(checks)>=84:break
                        if span>=row['legs'][0] or span>request['remaining']:continue
                        plan=tape(row['x'],row['legs'])[:span]
                        alt=test(plan,row,'refresh',None,True)
                        if alt is not None:
                            commit(alt);break
                    if result['commands'] is not None:break
        else:
            decision = choose(method, reply, origin, request["route"]["goal_xy"], request["remaining"],
                              certify, timer, emit_check)
            result = {"reason": decision.reason, "solver_calls": decision.solver_calls,
                      "certificate_durations": decision.certificate_durations, "proof": decision.proof,
                      "commands": None if decision.commands is None else decision.commands.tolist(),
                      "native_reply": reply, "certificates": checks,"planner":"native"}
    else:
        proof, pose = certify(np.zeros((request["count"], 2)), timer)
        result = {"proof": proof, "terminal_body": pose}
    result["forecast"] = forecast_mode
    timer.remaining()
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
