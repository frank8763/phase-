"""Compare two causal forecasts on exact measured stopped roots."""
import gzip
import hashlib
import json
import os
from types import SimpleNamespace

import numpy as np

from dispatch import CERTIFICATES,EXP,OFFSETS,OUT,PHASES,ROOT,STATIC,load

steer=load(EXP/"v2531_heldout_dynamic_steering_gate/steering_certificate.py")
axis=load(EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py")


def clip_lane(forecast):
    low,high=forecast["lo"].copy(),forecast["hi"].copy()
    low[:,:,1]=np.maximum(low[:,:,1],.8)
    high[:,:,1]=np.minimum(high[:,:,1],1.5)
    keep=(low<=high).all(axis=2)
    if not keep.any(axis=1).all():
        return None
    tick=np.arange(len(keep))
    first=keep.argmax(axis=1)
    return {**forecast,"lo":np.where(keep[:,:,None],low,low[tick,first][:,None,:]),
            "hi":np.where(keep[:,:,None],high,high[tick,first][:,None,:])}


def coverage(forecast,truth):
    lo,hi=(forecast[k] for k in ("lo","hi"))
    return float(max(0.,np.maximum(lo-truth[:,None],truth[:,None]-hi).max(axis=2).min(axis=1).max()))


def test(base,dense,fixed,geometry,saved,exact,directory):
    journal=[json.loads(line) for line in (directory/CERTIFICATES).read_text().splitlines()]
    refusal=next(row for row in journal if row["kind"]=="MOVE" and not row["proof"]["admitted"])
    start=refusal["tick"]
    tail=journal[-1]["stop_end"]
    assert tail==start+2200 and journal[-1]["normal_native"]==start
    expected=refusal["proof"]
    folder=directory/"vehicle"
    setup,commands=(base.read(folder/name) for name in ("SETUP.json","BODY_COMMANDS.json"))
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets=json.load(stream)
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as data,np.load(
        folder/"INITIAL_STATE.npz",allow_pickle=False,
    ) as initial:
        trace={k:data[k] for k in ("qpos","qvel","ctrl")}
        state=initial["state"]
    assert [p["native_tick"] for p in packets]==list(range(0,tail+1,5))
    assert len(commands)==tail and all(c[1:3]==[0.,0.] and not c[5] for c in commands[start:])
    public={k:setup[k] for k in ("known","actuator_ids","limits","slew_per_second","dt")}
    actor=axis.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
    vehicle=saved.SavedVehicle(trace,state,packets,commands,public)
    vehicle.adapter=exact.exact_adapter(dense.ref,public)
    production=fixed.ProductionGate(public)
    times=np.arange(steer.FORECAST+1)*setup["dt"]

    rows=[]
    fault=None
    for packet in packets:
        tick=packet["native_tick"]
        if fault is None:
            try:
                actor.observe({key:packet[key] for key in ("native_tick","time","xy","yaw","ranges")})
            except (AssertionError,RuntimeError,ValueError) as error:
                fault={"native":tick,"reason":f"{type(error).__name__}: {error}"}
        if tick-start not in OFFSETS:
            continue
        while vehicle.count<tick:
            command=commands[vehicle.count]
            vehicle.step(command[1],command[2],command[5])
        forecast=actor.bundle() if fault is None else None
        row={"native":tick,"elapsed_native":tick-start,
             "physical_speed_m_s":float(np.linalg.norm(vehicle.d.qvel[:2])),"causal_track_fault":fault}
        if forecast is None:
            rows.append(row)
            continue
        root=fixed.live_origin(vehicle,packet["time"])
        clipped=clip_lane(forecast)
        # This data is used only to check completed causal certificates.
        truth=exact.actor_at(setup["actor"],packet["time"]+times)
        for tag,current in (("original",forecast),("public_lane",clipped)):
            if current is None:
                continue
            restart,*_=steer.evaluate(production,root,expected["request"],actor,geometry,current)
            stop,*_=steer.evaluate(production,root,(0.,0.),actor,geometry,current)
            gap=coverage(current,truth)
            if tag=="original" and tick==start:
                assert restart==expected,(tick,restart,expected)
            row[tag]={"restart":restart,"hold":stop,"future_coverage_gap_m":gap,
                      "restart_qualified":restart["admitted"] and gap<=1e-7,
                      "hold_qualified":stop["admitted"] and gap<=1e-7}
        rows.append(row)
    assert len(rows)==len(OFFSETS) and rows[0]["original"]["restart"]==expected
    return {"fixed_original_request":expected["request"],"first_refused_native":start,"full_stop_native":tail,
            "checkpoints":rows,"actuator_reconstruction_error":vehicle.maximum_ctrl_error}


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
        rows={key:test(base,dense,fixed,geometry,saved,exact,scope/key/"drive")
              for key,(scope,_) in PHASES.items()}
        (OUT/"drive").mkdir()
        with (OUT/"drive/RESULT.json").open("x") as stream:
            json.dump({"passed":True,"conditions":rows,"new_physical_steps":0,"new_formal_outcomes":0},
                      stream,indent=2,allow_nan=False)
            stream.write("\n")


if __name__=="__main__":
    main()
