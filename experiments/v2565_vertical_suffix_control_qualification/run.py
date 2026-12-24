"""Check two tracked suffix schedules and their full predicted reserves."""
import gzip
import hashlib
import json
import math
import os
from types import SimpleNamespace

import numpy as np

from dispatch import EXP,FLOOR,LATER,LATEST,OUT,PATH,PHASES,PRIOR,ROOT,STATIC,STOP,load

geometry_screen = load(EXP/"v2564_vertical_stopped_suffix_windows/run.py","stopped_suffix_geometry")
shared = geometry_screen.shared
SPEED_LIMITS = np.array([.13,.03,.16])
PREFIX = 5


def predictor(fixed,exact,public,initial):
    obj = fixed.prediction.Predictor(fixed.rpccr_pose.public_setup(public),initial,fixed.rpccr_pose.PARAMETERS)
    obj.adapter = exact.exact_adapter(SimpleNamespace(PRODUCTION=fixed.production),public)
    obj.adapter.last = np.array(initial["last_ctrl"])
    obj.adapter.integral = initial["integral"]
    return obj


def legal_state(states,controls,previous,public):
    lo,hi = np.asarray(public["limits"]).T
    rate = np.asarray(public["slew_per_second"])*shared.DT
    return bool(
        np.isfinite(states).all() and np.isfinite(controls).all()
        and (np.max(abs(states[:,3:6]),axis=0)<=SPEED_LIMITS).all()
        and (controls>=lo-1e-10).all() and (controls<=hi+1e-10).all()
        and (abs(np.diff(np.vstack((previous,controls)),axis=0))<=rate+1e-10).all()
        and np.linalg.norm(states[-50:,3:5],axis=1).max()<=.03
        and abs(states[-50:,[5,7]]).max()<=.03
    )


def first_equivalence(fixed,exact,public,root,prod,first):
    code,_,truth,initial = prod.trace(root,*first,capture=True)
    assert code==0 and truth.shape==(PREFIX+STOP,12)
    obj = predictor(fixed,exact,public,initial)
    rows = []
    for tick in range(PREFIX+STOP):
        state,control = obj.step(*(first if tick<PREFIX else (0.,0.)))
        rows.append(np.r_[state,control])
    error = float(np.max(abs(np.asarray(rows)-truth)))
    assert error<=1e-8,error
    return error,initial


def route(fixed,exact,public,initial,driver,task,commands,mode):
    obj = predictor(fixed,exact,public,initial)
    follow = driver.Reference(task)
    requests,states,controls,integrals = [],[obj.state.copy()],[],[obj.adapter.integral]
    accepted = None
    normal = len(commands)-STOP
    terminal_pose = False
    if mode=="recorded":
        assert all(row[1:3]==[0.,0.] and not row[5] for row in commands[-STOP:])
    for tick in range(len(commands)):
        if tick>=normal or terminal_pose:
            request = (0.,0.)
        elif mode=="recorded":
            assert not commands[tick][5]
            request = tuple(commands[tick][1:3])
        elif tick%PREFIX==0:
            x,y,yaw,v,_,w,*_ = obj.state
            delta = abs(math.remainder(yaw-task["goal_yaw"],math.tau))
            terminal_pose = math.dist((x,y),task["goal_xy"])<=task["pose_stop_radius_m"] and delta<=.15
            if terminal_pose:
                normal = tick
                request = (0.,0.)
            else:
                proxy = SimpleNamespace(body=lambda:(x,y,yaw,v,w),scan=lambda:None)
                v_request,w_request,_ = follow.solve(proxy,task["goal_xy"])
                request = (v_request,w_request)
        else:
            request = accepted
        speed,yaw_rate = request
        assert 0.<=speed<=.1 and abs(yaw_rate)<=speed/1.32+1e-12,request
        state,control = obj.step(*request)
        accepted = request
        requests.append(request)
        states.append(state)
        controls.append(control)
        integrals.append(obj.adapter.integral)
        if tick+1==normal+STOP:
            break
    assert len(requests)==normal+STOP and all(row==(0.,0.) for row in requests[-STOP:])
    return np.asarray(states),np.asarray(controls),np.asarray(integrals),requests,normal


def backups(prod,policy,field,bounds,states,controls,integrals,requests,normal,initial):
    lo,hi = bounds
    indices = set(range(0,normal,PREFIX))|{normal}
    indices |= {i for i in range(1,normal) if requests[i]!=requests[i-1]}
    trials = []
    for tick in sorted(indices):
        starting_control = initial["last_ctrl"] if tick==0 else controls[tick-1]
        raw = np.zeros((PREFIX+STOP,12))
        metrics = np.zeros(3)
        code = prod.production(np.ascontiguousarray(states[tick]),np.ascontiguousarray(starting_control),
                               float(integrals[tick]),prod.limits,prod.rates,prod.params,
                               prod.rectangles,len(prod.rectangles),prod.circles,len(prod.circles),
                               0.,0.,metrics,raw.ctypes.data)
        assert code==0 and np.isfinite(raw).all()
        poses = np.vstack((states[tick,:3],raw[:STOP,:3]))
        lower,upper = lo[tick:tick+STOP+1],hi[tick:tick+STOP+1]
        moving = policy.motion_tracker.paired_rectangle_clearance(field,poses,(lower+upper)/2,(upper-lower)/2)
        actor_lower = float(moving.min()-shared.PADDING)
        static_lower = float(min(metrics[:2])-shared.GEOMETRY_PADDING)
        admitted = bool(metrics[2] and min(actor_lower,static_lower)>=FLOOR)
        trials.append({"native":tick,"actor_lower_m":actor_lower,"static_lower_m":static_lower,
                       "legal":bool(metrics[2]),"admitted":admitted})
    refusals = [row for row in trials if not row["admitted"]]
    return {"tested":len(trials),"refused":len(refusals),"first_refusal":refusals[0] if refusals else None,
            "worst_lower_m":min(min(row["actor_lower_m"],row["static_lower_m"]) for row in trials)}


def evaluate(base,dense,fixed,driver,axis,periodic,policy,saved,exact,archive,key,cell):
    folder = LATER/key/"drive/vehicle"
    setup,commands = (base.read(folder/name) for name in ("SETUP.json","BODY_COMMANDS.json"))
    task = base.read(PRIOR/key/"TASK.json")
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets = json.load(stream)
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as data,np.load(
        folder/"INITIAL_STATE.npz",allow_pickle=False,
    ) as start:
        traces = {name:data[name] for name in ("qpos","qvel","ctrl")}
        state = start["state"]
    native = cell["actual_stopped_native"]
    assert len(commands)==native==len(traces["qpos"]) and packets[-1]["native_tick"]==native
    public = {name:setup[name] for name in ("known","actuator_ids","limits","slew_per_second","dt")}
    vehicle = saved.SavedVehicle(traces,state,packets,commands,public)
    vehicle.adapter = exact.exact_adapter(dense.ref,public)
    for command in commands:
        vehicle.step(command[1],command[2],command[5])
    assert vehicle.count==native
    clock = packets[-1]["time"]
    root = fixed.live_origin(vehicle,clock)
    actor = axis.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
    first,history,fault = geometry_screen.phase_history(actor,packets)
    assert first is not None and fault is None and len(history)==cell["causal_history_frames"]
    commands = archive[cell["nearest_reference_native"]:]
    assert len(commands)==cell["suffix_moving_native"]+STOP
    ages = np.arange(len(commands)+1)*shared.DT
    bounds = shared.hull(actor,history,clock,ages,periodic,policy.union_belief)["periodic_history"]
    assert bounds is not None
    field = policy.Gate(public).footprint
    prod = fixed.ProductionGate(public)
    error,initial = first_equivalence(fixed,exact,public,root,prod,commands[0][1:3])
    entries = {}
    lo,hi = bounds
    for mode in ("recorded","modeled_reference"):
        states,controls,integrals,requests,normal = route(fixed,exact,public,initial,driver,task,commands,mode)
        static = policy.pose_values(field,states[:,:3])-shared.GEOMETRY_PADDING
        lower,upper = lo[:len(states)],hi[:len(states)]
        dynamic = policy.motion_tracker.paired_rectangle_clearance(field,states[:,:3],(lower+upper)/2,(upper-lower)/2)-shared.PADDING
        margin = np.minimum(static,dynamic)
        refusal = np.flatnonzero(margin<FLOOR)
        legal = legal_state(states,controls,initial["last_ctrl"],public)
        distance = math.dist(states[-1,:2],task["goal_xy"])
        heading = abs(math.remainder(states[-1,2]-task["goal_yaw"],math.tau))
        arrived = bool(distance<=.45 and heading<=.15 and np.linalg.norm(states[-1,3:5])<=.03)
        valid = legal and not len(refusal)
        contingency = backups(prod,policy,field,bounds,states,controls,integrals,requests,normal,initial) if valid else None
        entries[mode] = {
            "moving_native":normal,"brake_native":STOP,"legal":legal,"predicted_pose_arrival":arrived,
            "terminal_distance_m":distance,"terminal_heading_error_rad":heading,
            "static_lower_m":float(static.min()),"actor_lower_m":float(dynamic.min()),
            "first_margin_refusal_native":int(refusal[0]) if len(refusal) else None,
            "course_and_brake_pass":valid,"contingencies":contingency,
            "control_state_sha256":hashlib.sha256(np.column_stack((states[1:],controls)).astype("<f8").tobytes()).hexdigest(),
            "qualified_before_coverage_audit":bool(valid and arrived and contingency is not None and not contingency["refused"]),
        }
    truth = exact.actor_at(setup["actor"],clock+ages)
    gap = float(max(0.,np.maximum(lo-truth,truth-hi).max()))
    for value in entries.values():
        value["qualified"] = value["qualified_before_coverage_audit"] and gap<=1e-7
    return {"actual_stopped_native":native,"reference_suffix_native":cell["nearest_reference_native"],
            "first_5_plus_2200_cpp_equivalence_max_error":error,"actual_allocator_reconstruction_error":vehicle.maximum_ctrl_error,
            "periodic_actor_coverage_gap_m":gap,"methods":entries}


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    dense=load(EXP/"v2390_dense_causal_prospective/run.py")
    fixed=load(EXP/"v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT=STATIC
    driver=load(EXP/"v2330_static_terminal_alignment/paired_drive.py")
    axis=load(EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py")
    periodic=load(EXP/"v2361_crossing_periodic_constraint_tube/tube.py")
    saved=load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    import policy
    with base.locks():
        for path,digest in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
        cells=base.read(LATEST/"drive/RESULT.json")["conditions"][LATER.name]
        archive=base.read(PATH/"vehicle/BODY_COMMANDS.json")
        assert len(archive)==9595+STOP
        results={}
        for key in PHASES:
            results[key]=evaluate(base,dense,fixed,driver,axis,periodic,policy,saved,exact,archive,key,cells[key])
            print(key,json.dumps(results[key],allow_nan=False),flush=True)
        (OUT/"drive").mkdir()
        (OUT/"drive/RESULT.json").write_text(json.dumps({
            "passed":True,"conditions":results,"new_physical_steps":0,"new_formal_outcomes":0,
        },indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
