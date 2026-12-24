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
            latest_segment.update(motion_margin_m=float(clearance[:n+1].min() - runner.committed.FLOOR),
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
            checks.append(dict(row, segment=dict(latest_segment)))
        if use_offset:
            from offset_solver import search, tape
            args={**request,'family':prior['family']}
            from generate import intents,geometric
            signal=request['advice']
            if signal is None:signal=geometric(origin['body'],request['route']['goal_xy'])
            args['intents']=intents(*signal)
            candidates=search(args,bounds,(runner,driver,fixed,policy),terminal=station<=1.25)
            goal=request['route']['goal_xy']
            from reorder import reorder
            original,baseinfo=reorder([x for x in candidates if x['index']<8],origin,goal,None)
            extras,plusinfo=reorder([x for x in candidates if x['index']>=8],origin,goal,None)
            nb=baseinfo['recoverable']; ne=plusinfo['recoverable']
            # Never displace a complete incumbent. Allow new incomplete paths
            # only after the original full-leg choices when no exit is certified.
            candidates=(extras[:ne]+original+extras[ne:]) if nb==0 and ne else original+extras
            assessment=dict(original_count=nb,extra_count=ne,signal=signal,
                source='sac' if request['advice'] is not None else 'geometric',
                eligible_new=bool(nb==0 and ne),order=[x['index'] for x in candidates])
            from outlet import clearance_to_exit,revise
            exit_gap=clearance_to_exit(candidates[0],origin['body'],yaw,station)
            assessment['outlet_slack']=exit_gap
            if exit_gap<0 and os.environ['PHASE_RECOURSE']!='plain':
                candidates,assessment['recourse']=revise(args,bounds,(runner,driver,fixed,policy),candidates,
                    station,os.environ['PHASE_RECOURSE']=='branch')
            dist=math.dist(origin['body'][:2],goal)
            result=dict(reason='bounded_nonarrival',solver_calls=1,certificate_durations=[],proof=None,
                        commands=None,native_reply=None,certificates=checks,planner='offset',
                        reserve=assessment,candidates=candidates,station_m=float(station))
            seen=set()
            timing=[]
            def test(u,row,kind,drift,shortened=False,factor=None):
                proof,pose=certify(np.vstack((u,np.zeros((STOP_TICKS,2)))),timer)
                end,angle=error(pose,goal,yaw)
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
                if variant!='no_align' and end<=.45 and abs(angle)>.075:
                    options=[chosen]
                    for q in align(u,angle):
                        if len(checks)>=84:break
                        alt=test(q,{'index':idx},'align',None)
                        if alt is not None and alt[2]<=.45:options.append(alt)
                    u,proof,end,angle,kind,idx=min(options,key=lambda z:final_score(z[2],z[3]))
                result.update(reason='forward',proof=proof,commands=u.tolist(),selected=idx,
                              selected_kind=kind,terminal_prediction=[end,angle])
            for cut in [None,1600,800,400,160]:
                for row in candidates:
                    if len(checks)>=84:break
                    n=row['legs'][0] if cut is None else cut
                    if (cut is not None and n>=row['legs'][0]) or n>request['remaining']:continue
                    plan=tape(row['x'],row['legs'])[:row['legs'][0]]
                    drift=abs(math.remainder(float(plan[:,1].sum()*.01)-(row['ends'][0][2]-origin['body'][2]),math.tau))
                    shorten=bool((station>1.25 or row['index']>=8) and len(plan)>800 and drift>.30)
                    if shorten:
                        if cut is not None and cut>=800:continue
                        n=min(n,800)
                    for span in (n,1600,800):
                        if len(checks)>=84:break
                        if span>n or (row['index'],span) in seen:continue
                        seen.add((row['index'],span))
                        u=plan[:span]
                        chosen=test(u,row,'route',drift,shorten or span<n)
                        if chosen is not None:
                            commit(chosen)
                            break
                        if (cut is None and variant!='no_time' and checks[-1]['progress_m']>=.005
                            and latest_segment['first_bad_offset'] is not None):
                            timing.append((row,u,drift))
                        if not latest_segment['tracking_veto'] and span==n:break
                    if result['commands'] is not None:break
                if result['commands'] is not None:break
                if cut is None and timing:
                    # Test both advancing through the gap and letting it pass.
                    # Preserve certificate slots for the original short prefixes.
                    budget=min(12,max(0,84-len(checks)-4*len(candidates)))
                    options=[]
                    for row,u,drift in timing:
                        if budget<=0:break
                        for scale,q in clocks(u):
                            if budget<=0:break
                            budget-=1
                            alt=test(q,row,'clock',drift,factor=scale)
                            if alt is not None:options.append(alt)
                    if options:
                        commit(min(options,key=lambda z:(z[2],abs(z[3]))))
                        break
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
