"""Test one fixed outer-set refinement on exact live refusal roots."""
import gzip
import hashlib
import json
import os
from types import SimpleNamespace

import numpy as np

from dispatch import CONDS,EXP,OUT,PRIOR,RECOVERY,ROOT,STATIC,load

steer = load(EXP/"v2531_heldout_dynamic_steering_gate/steering_certificate.py")
periodic = load(EXP/"v2361_crossing_periodic_constraint_tube/tube.py")


def intersect(forecast, interval):
    if interval is None:
        return None
    lo,hi = forecast["lo"].copy(),forecast["hi"].copy()
    lo[:,:,1]=np.maximum(lo[:,:,1],interval[0][:,None])
    hi[:,:,1]=np.minimum(hi[:,:,1],interval[1][:,None])
    valid=(lo<=hi).all(axis=2)
    if not valid.any(axis=1).all():
        return None
    first=valid.argmax(axis=1)
    ticks=np.arange(len(valid))
    # Empty branches are replaced with one nonempty branch so the union stays identical.
    lo=np.where(valid[:,:,None],lo,lo[ticks,first][:,None,:])
    hi=np.where(valid[:,:,None],hi,hi[ticks,first][:,None,:])
    return {**forecast,"lo":lo,"hi":hi}


def coverage(forecast, truth):
    lo,hi=(forecast[k] for k in ("lo","hi"))
    return float(max(0.,np.maximum(lo-truth[:,None],truth[:,None]-hi).max(axis=2).min(axis=1).max()))


def evaluate(base,dense,fixed,geometry,saved,exact,key,audit):
    folder=PRIOR/key/"drive/vehicle"
    setup,commands=(base.read(folder/name) for name in ("SETUP.json","BODY_COMMANDS.json"))
    row=audit["first_refused"]
    assert row["kind"]=="ROUTE" and not row["certificate"]["admitted"]
    tick=row["tick"]
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets=json.load(stream)[:tick//5+1]
    assert [p["native_tick"] for p in packets]==list(range(0,tick+1,5))
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as archive, np.load(
        folder/"INITIAL_STATE.npz",allow_pickle=False,
    ) as initial:
        trace={key:archive[key] for key in ("qpos","qvel","ctrl")}
        state=initial["state"]
    public={key:setup[key] for key in ("known","actuator_ids","limits","slew_per_second","dt")}
    actor=dense.ref.GATES["RP-CCR-AXIS"](public)
    measured=saved.SavedVehicle(trace,state,packets,commands,public)
    measured.adapter=exact.exact_adapter(dense.ref,public)
    for request in commands[:tick]:
        measured.step(request[1],request[2],request[5])
    samples=[]
    for packet in packets:
        actor.observe({key:packet[key] for key in ("native_tick","time","xy","yaw","ranges")})
        if actor.estimate is not None and packet["native_tick"]%50==0:
            cells=np.asarray(actor.estimate["outer_state_cells"])
            samples.append((packet["time"],cells[:,0,1].min(),cells[:,1,1].max()))
    model=fixed.ProductionGate(public)
    clock=packets[-1]["time"]
    root=fixed.live_origin(measured,clock)
    baseline=actor.bundle()
    original,*_=steer.evaluate(model,root,row["certificate"]["request"],actor,geometry,baseline)
    assert original==row["certificate"]
    from adaptive import TIMES

    sample=[r for r in samples if r[0]>=clock-40.]
    forecast=intersect(baseline,periodic.bounds(sample,clock+TIMES))
    revised=None
    if forecast is not None:
        revised,*_=steer.evaluate(model,root,original["request"],actor,geometry,forecast)
        assert revised["trace_sha256"]==original["trace_sha256"]
    truth=exact.actor_at(setup["actor"],clock+TIMES)
    gap=coverage(baseline,truth)
    refined_gap=None if forecast is None else coverage(forecast,truth)
    return {"native":tick,"measurement_frames":len(packets),"contractor_history_frames":len(sample),
            "baseline":original,"refined":revised,"baseline_coverage_gap_m":gap,
            "refined_coverage_gap_m":refined_gap,
            "qualified_refinement":bool(revised and revised["admitted"] and refined_gap<=1e-7)}


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    dense=load(EXP/"v2390_dense_causal_prospective/run.py")
    fixed=load(EXP/"v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT=STATIC
    guard=load(EXP/"v2305_crossing_brake/screen.py")
    from policy import motion_tracker

    geometry=SimpleNamespace(GEOMETRY=guard,motion_tracker=motion_tracker)
    saved=load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    with base.locks():
        for name,expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==expected,name
        states=base.read(RECOVERY/"SUMMARY/drive/RESULT.json")["conditions"]
        results={}
        for key in CONDS:
            audit=states[key]["recovered_audit"]
            eligible=isinstance(audit,dict) and audit.get("passed") and audit.get("observation")=="safety_refusal"
            results[key]=evaluate(base,dense,fixed,geometry,saved,exact,key,audit) if eligible else {
                "classification":"unexecuted","reason":"no_verified_causal_refusal_record"}
        (OUT/"drive").mkdir()
        with (OUT/"drive/RESULT.json").open("x") as f:
            json.dump({"conditions":results,"new_physical_steps":0,"new_formal_outcomes":0},
                      f,indent=2,allow_nan=False)
            f.write("\n")


if __name__ == "__main__":
    main()
