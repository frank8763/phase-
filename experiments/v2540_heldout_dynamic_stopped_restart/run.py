"""Test restart and renewed stopping at measured post-refusal roots."""
import gzip
import hashlib
import json
import os
from types import SimpleNamespace

import numpy as np

from dispatch import EXP,OUT,PHASES,ROOT,STATIC,load

steer=load(EXP/"v2531_heldout_dynamic_steering_gate/steering_certificate.py")
OFFSETS=(0,500,1000,2200)


def test(base,dense,fixed,geometry,saved,exact,directory):
    journal=[json.loads(line) for line in (directory/"MOVING_CERTIFICATES.jsonl").read_text().splitlines()]
    refused=next(r for r in journal if r["kind"]=="ROUTE" and not r["certificate"]["admitted"])
    final=journal[-1]
    start=refused["tick"]
    assert final["kind"]=="TERMINAL" and final["normal_native"]==start and final["stop_end"]==start+OFFSETS[-1]
    expected={k:v for k,v in refused["certificate"].items() if k!="speed_bank_trials"}
    command=expected["request"]
    folder=directory/"vehicle"
    setup,commands=(base.read(folder/name) for name in ("SETUP.json","BODY_COMMANDS.json"))
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets=json.load(stream)
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as data,np.load(
        folder/"INITIAL_STATE.npz",allow_pickle=False,
    ) as initial:
        trace=dict(data)
        state=initial["state"]
    assert len(commands)==len(trace["time"])==final["stop_end"]
    assert [p["native_tick"] for p in packets]==list(range(0,final["stop_end"]+1,5))
    assert all(r[1:3]==[0.,0.] for r in commands[start:])
    public={key:setup[key] for key in ("known","actuator_ids","limits","slew_per_second","dt")}
    actor=dense.ref.GATES["RP-CCR-AXIS"](public)
    vehicle=saved.SavedVehicle(trace,state,packets,commands,public)
    vehicle.adapter=exact.exact_adapter(dense.ref,public)
    production=fixed.ProductionGate(public)
    from adaptive import TIMES

    results=[]
    fault=None
    for scan in packets:
        tick=scan["native_tick"]
        if fault is None:
            try:
                actor.observe({field:scan[field] for field in ("native_tick","time","xy","yaw","ranges")})
            except (AssertionError,RuntimeError,ValueError) as error:
                fault={"native":tick,"reason":f"{type(error).__name__}: {error}"}
        if tick-start not in OFFSETS:
            continue
        while vehicle.count<tick:
            c=commands[vehicle.count]
            vehicle.step(c[1],c[2],c[5])
        forecast=actor.bundle() if fault is None else None
        result={"native":tick,"offset_from_refusal":tick-start,
                "measured_speed_m_s":float(np.linalg.norm(vehicle.d.qvel[:2])), "causal_track_fault":fault}
        if forecast is not None:
            root=fixed.live_origin(vehicle,scan["time"])
            restart,*_=steer.evaluate(production,root,command,actor,geometry,forecast)
            hold,*_=steer.evaluate(production,root,(0.,0.),actor,geometry,forecast)
            if tick==start:
                assert restart==expected,(restart,expected)
            truth=exact.actor_at(setup["actor"],scan["time"]+TIMES)
            lo,hi=(forecast[key] for key in ("lo","hi"))
            gap=max(0.,float(np.maximum(lo-truth[:,None],truth[:,None]-hi).max(axis=2).min(axis=1).max()))
            result.update(restart=restart,hold=hold,coverage_gap_m=gap,
                          restart_qualified=restart["admitted"] and gap<=1e-7,
                          hold_qualified=hold["admitted"] and gap<=1e-7)
        results.append(result)
    assert len(results)==len(OFFSETS) and results[0]["restart"]==expected
    return {"command":command,"refusal":start,"certified_stop_end":final["stop_end"],
            "checkpoints":results,"reconstructed_actuator_error":vehicle.maximum_ctrl_error,
            "late_restart_qualified":results[-1].get("restart_qualified",False),
            "late_hold_qualified":results[-1].get("hold_qualified",False)}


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
        for path,expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==expected,path
        results={key:test(base,dense,fixed,geometry,saved,exact,scope/key/"drive")
                 for key,(scope,_) in PHASES.items()}
        (OUT/"drive").mkdir()
        with (OUT/"drive/RESULT.json").open("x") as f:
            json.dump({"conditions":results,"new_physical_steps":0,"new_formal_outcomes":0},
                      f,indent=2,allow_nan=False)
            f.write("\n")


if __name__=="__main__":
    main()
