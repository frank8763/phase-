"""Screen an archived full route using only causal stationary observations."""
import gzip
import hashlib
import json
import math
import os

import numpy as np

from dispatch import CHECKPOINTS, EXP, FLOOR, OBSERVATION, ORACLE, OUT, PATH, PHASES, ROOT, STOP, WAIT_SECONDS, load

DT = .01
TICKS_PER_SECOND = 100
GEOMETRY_PADDING = .002
PADDING = GEOMETRY_PADDING + .08*.5
PUBLIC_LOW = np.asarray([-5.,.8])
PUBLIC_HIGH = np.asarray([5.,1.5])


def poses(q):
    w,x,y,z = q[:,3:7].T
    yaw = np.arctan2(2*(w*z+x*y),1-2*(y*y+z*z))
    return np.column_stack((q[:,:2],yaw))


def read_path():
    folder = PATH/"vehicle"
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as path, np.load(
        folder/"INITIAL_STATE.npz",allow_pickle=False,
    ) as zero:
        q = path["qpos"]
        assert len(q) == 9595+STOP
        assert np.allclose(path["time"],np.arange(1,len(q)+1)*DT,atol=1e-10,rtol=0.)
        return poses(np.vstack((zero["state"][1:1+q.shape[1]],q)))


def hull(actor,history,clock,ages,periodic,union):
    shape = (len(ages),2)
    broad = (np.broadcast_to(PUBLIC_LOW,shape),np.broadcast_to(PUBLIC_HIGH,shape))
    if actor.axis_gate.estimate is None:
        return {"public_strip":broad,"axis_cells":None,"periodic_history":None}
    current = actor.bundle()
    assert current["tracked_at_s"] == clock
    cells = np.asarray(actor.axis_gate.estimate["outer_state_cells"])
    low,high = np.empty(shape),np.empty(shape)
    # Reduce each time group before constructing the next reachability batch.
    for start in range(0,len(ages),512):
        end = min(start+512,len(ages))
        lo,hi = union.future_cells(cells,ages[start:end])
        low[start:end,0],high[start:end,0] = lo[:,:,1].min(axis=1),hi[:,:,1].max(axis=1)
    low[:,1],high[:,1] = -cells[:,1,0].max(),-cells[:,0,0].min()
    n = len(current["lo"])
    assert np.all(low[:n]<=current["lo"].min(axis=1)+1e-10)
    assert np.all(high[:n]>=current["hi"].max(axis=1)-1e-10)
    low,high = np.maximum(low,PUBLIC_LOW),np.minimum(high,PUBLIC_HIGH)
    if np.any(low>high):
        return {"public_strip":broad,"axis_cells":None,"periodic_history":None}
    recent = [p for p in history if p[0]>=clock-40.]
    narrowed = None
    if len(recent)>=3:
        interval = periodic.bounds(recent,clock+ages)
        if interval is not None:
            minimum,maximum = low.copy(),high.copy()
            minimum[:,0] = np.maximum(low[:,0],interval[0])
            maximum[:,0] = np.minimum(high[:,0],interval[1])
            if np.all(minimum<=maximum):
                narrowed = (minimum,maximum)
    return {"public_strip":broad,"axis_cells":(low,high),"periodic_history":narrowed}


def score(boxes,path,stationary,field,geometry,static):
    if boxes is None:
        return {"available":False}
    lo,hi = boxes
    length = len(path)
    path_static,stationary_static = static
    hold_ticks = WAIT_SECONDS*TICKS_PER_SECOND+1
    held = geometry(field,np.broadcast_to(stationary,(hold_ticks,3)),
                    (lo[:hold_ticks]+hi[:hold_ticks])/2,(hi[:hold_ticks]-lo[:hold_ticks])/2)-PADDING
    held = np.minimum.accumulate(np.minimum(held,stationary_static))
    trials = []
    for wait in range(WAIT_SECONDS+1):
        start = wait*TICKS_PER_SECOND
        assert start+length<=len(lo)
        lower,upper = lo[start:start+length],hi[start:start+length]
        moving = geometry(field,path,(lower+upper)/2,(upper-lower)/2)-PADDING
        moving = np.minimum(moving,path_static)
        normal = float(moving[:-STOP].min())
        brake = float(moving[-STOP:].min())
        worst = int(np.argmin(moving))
        margin = min(float(held[start]),normal,brake)
        trials.append({"relative_wait_s":wait,"stationary_wait_m":float(held[start]),
                       "route_motion_m":normal,"route_full_stop_m":brake,"lower_m":margin,
                       "path_worst_native":worst,"geometry_pass":margin>=FLOOR})
    eligible = [row["relative_wait_s"] for row in trials if row["geometry_pass"]]
    return {"available":True,"causal_eligible_wait_seconds":eligible,
            "first_causal_eligible_wait_s":eligible[0] if eligible else None,
            "best":max(trials,key=lambda row:row["lower_m"]),"trials":trials}


def audit(trials,boxes,key,tick,clock,ages,path,oracle,actor_truth,position):
    if boxes is None:
        return trials
    # Add only evaluator data after every causal score and selection is frozen.
    truth = position(actor_truth,clock+ages)
    lo,hi = boxes
    gap = np.maximum(lo-truth,truth-hi).max(axis=1)
    trials["maximum_actor_coverage_gap_m"] = float(max(0.,gap.max()))
    trials["causal_candidates_verified_for_coverage"] = [
        wait for wait in trials["causal_eligible_wait_seconds"]
        if gap[:wait*TICKS_PER_SECOND+len(path)].max()<=1e-7
    ]
    for row in trials["trials"]:
        absolute = tick//TICKS_PER_SECOND+row["relative_wait_s"]
        reference = oracle.get(absolute)
        row["matched_oracle_lower_m"] = None if reference is None else min(reference["details"][key].values())
    best = trials["best"]
    i = best["path_worst_native"]
    j = best["relative_wait_s"]*TICKS_PER_SECOND+i
    trials["best_path_worst_xy_m"] = path[i,:2].tolist()
    trials["best_path_worst_actor_box_width_m"] = (hi[j]-lo[j]).tolist()
    return trials


def evaluate(base,dense,key,path,oracle,axis,periodic,policy,position):
    folder = OBSERVATION/key/"REFERENCE/drive/vehicle"
    setup = base.read(folder/"SETUP.json")
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets = json.load(stream)
    assert [p["native_tick"] for p in packets]==list(range(0,STOP+1,5))
    public = {name:setup[name] for name in ("known","actuator_ids","limits","slew_per_second","dt")}
    assert setup["known"]==base.read(PATH/"vehicle/SETUP.json")["known"]
    assert setup["dt"]==DT
    actor = axis.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
    field = policy.Gate(public).footprint
    path_static = policy.pose_values(field,path)-GEOMETRY_PADDING
    ages = np.arange(WAIT_SECONDS*TICKS_PER_SECOND+len(path))*DT
    history, measurements = [], []
    for packet in packets:
        tick = packet["native_tick"]
        actor.observe({k:packet[k] for k in ("native_tick","time","xy","yaw","ranges")})
        estimate = actor.axis_gate.estimate
        if estimate is not None and tick%50==0:
            cells = np.asarray(estimate["outer_state_cells"])
            history.append((packet["time"],cells[:,0,1].min(),cells[:,1,1].max()))
        if tick not in CHECKPOINTS:
            continue
        stationary = np.asarray([*packet["xy"],packet["yaw"]])
        stationary_static = float(policy.pose_values(field,stationary[None])[0]-GEOMETRY_PADDING)
        arms = hull(actor,history,packet["time"],ages,periodic,policy.union_belief)
        scored = {label:score(box,path,stationary,field,policy.motion_tracker.paired_rectangle_clearance,
                             (path_static,stationary_static)) for label,box in arms.items()}
        for label,boxes in arms.items():
            audit(scored[label],boxes,key,tick,packet["time"],ages,path,oracle,setup["actor"],position)
        measurements.append({"native":tick,"packets_available":tick//5+1,"history_frames":len(history),
                             "start_pose_delta_m":math.dist(stationary[:2],path[0,:2]),
                             "start_yaw_delta_rad":abs(math.remainder(stationary[2]-path[0,2],math.tau)),
                             "methods":scored})
        print(f"{key} native={tick} causal history={len(history)}",flush=True)
    assert [r["native"] for r in measurements]==list(CHECKPOINTS)
    return measurements


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    dense = load(EXP/"v2390_dense_causal_prospective/run.py")
    axis = load(EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py")
    periodic = load(EXP/"v2361_crossing_periodic_constraint_tube/tube.py")
    exact = load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    import policy

    with base.locks():
        for file,digest in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/file).read_bytes()).hexdigest()==digest,file
        path = read_path()
        oracle = {row["delay_s"]:row for row in base.read(ORACLE)["all_delays"]}
        values = {key:evaluate(base,dense,key,path,oracle,axis,periodic,policy,exact.actor_at) for key in PHASES}
        (OUT/"drive").mkdir()
        result = {"passed":True,"conditions":values,"recorded_motion_native":len(path)-1-STOP,
                  "recorded_stop_native":STOP,"threshold_m":FLOOR,"timing_and_geometry_padding_m":PADDING,
                  "new_physical_steps":0,"new_formal_outcomes":0}
        # Compact each trial: the independent archive preserves all rows.
        (OUT/"drive/RESULT.json").write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")


if __name__=="__main__":
    main()
