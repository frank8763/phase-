"""Independently replay the complete refuge's command and causal authority tape."""
import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np

from dispatch import ANCHOR,EXP,HERE,KEY,PRIOR,REFERENCE,ROOT_NATIVE,STOP,load

runner=load(HERE/"run.py","upstream_refuge_trajectory_audit")
sensor=load(EXP/"v2551_vertical_common_full_stop_departure/audit.py","upstream_refuge_sensor_audit")


def main(drive,key):
    assert key==KEY
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    saved=load(EXP/"v2352_online_entry_trace_validation/screen.py")
    modules=runner.reference.modules()
    driver,dense,_,_=modules
    task=base.read(PRIOR/key/"TASK.json")
    folder=drive/"vehicle"
    setup,commands=(base.read(folder/name) for name in ("SETUP.json","BODY_COMMANDS.json"))
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets=json.load(stream)
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as data,np.load(
        folder/"INITIAL_STATE.npz",allow_pickle=False,
    ) as initial:
        trace,state=dict(data),initial["state"]
    q,v,clock=(trace[k] for k in ("qpos","qvel","time"))
    assert len(commands)==len(q)
    assert all(c[1:3]==[0.,0.] and not c[5] for c in commands[ROOT_NATIVE:])
    assert [p["native_tick"] for p in packets]==list(range(0,len(q)+1,5))
    assert trace["clearance"].min()>=.15-1e-8 and trace["self_margin"].min()>=-1e-10
    for end in range(ROOT_NATIVE+STOP,len(q)+1,STOP):
        assert np.linalg.norm(v[end-50:end,:2],axis=1).max()<=.03 and abs(v[end-50:end,5]).max()<=.03
    sensor.check_sensor_prefix(packets,setup["actor"],setup,trace,state,exact)
    replay=saved.SavedVehicle(trace,state,packets,commands,setup)
    replay.adapter=exact.exact_adapter(dense.ref,setup)
    yaw=np.arctan2(2*(q[:,3]*q[:,6]+q[:,4]*q[:,5]),1-2*(q[:,5]**2+q[:,6]**2))
    last,spans=0,0
    maximum_gap,minimum_reserve=0.,float("inf")

    def authority(begin,end,certificate):
        nonlocal last,spans,maximum_gap,minimum_reserve
        origin,poses,tube,minimum=certificate
        assert begin==last and origin<=begin<end<=origin+len(poses)-1
        lo,hi=(tube[name] for name in ("lo","hi"))
        stamp=float(clock[origin-1]) if origin else float(state[0])
        truth=exact.actor_at(setup["actor"],stamp+setup["dt"]*np.arange(len(lo)))
        gap=float(np.maximum(lo-truth[:,None],truth[:,None]-hi).max(axis=2).min(axis=1).max())
        expected=poses[begin-origin+1:end-origin+1]
        delta=expected[:,2]-yaw[begin:end]
        errors=np.linalg.norm(q[begin:end,:2]-expected[:,:2],axis=1)+(
            math.hypot(.44,.375)*abs(np.arctan2(np.sin(delta),np.cos(delta))))
        reserve=minimum-.15-float(errors.max())
        assert gap<=1e-7 and reserve>=0,(begin,end,gap,reserve)
        last=end
        spans+=1
        maximum_gap=max(maximum_gap,gap)
        minimum_reserve=min(minimum_reserve,reserve)

    def match(actual,anchor,native,contacts):
        assert actual.count==native
        with np.load(anchor/"NATIVE_TRACE.npz",allow_pickle=False) as old:
            assert all(np.array_equal(trace[k][:native],old[k][:native]) for k in old.files)
        with gzip.open(anchor/"SENSORS.json.gz","rt") as stream:
            assert actual.sensor_rows==json.load(stream)[:native//5+1]
        if contacts:
            with gzip.open(anchor/"CONTACTS.json.gz","rt") as original,gzip.open(
                folder/"CONTACTS.json.gz","rt",
            ) as current:
                assert json.load(current)[:native+1]==json.load(original)[:native+1]

    reconstructed=drive/"RECONSTRUCTED"
    reconstructed.mkdir()
    result=runner.execute(replay,setup,task,modules,base,reconstructed,
                          lambda actual:match(actual,REFERENCE/key/"drive/vehicle",ROOT_NATIVE,True),
                          lambda actual:match(actual,PRIOR/key/"REFERENCE/drive/vehicle",STOP,False),
                          authority,
                          lambda actual:match(actual,ANCHOR/key/"drive/vehicle",runner.ORIGINAL_END,True))
    for name in ("APPROACH_CERTIFICATES.jsonl","REFUGE_CERTIFICATES.jsonl"):
        assert (reconstructed/name).read_bytes()==(drive/name).read_bytes()
    assert last==replay.count==len(q)==result["actual_native"]

    tracker=runner.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],setup)
    first=None
    last_observation=None
    fault=None
    for packet in packets:
        try:
            tracker.observe({k:packet[k] for k in ("native_tick","time","xy","yaw","ranges")})
            estimate=tracker.axis_gate.estimate
            if estimate is None:
                continue
            tick=packet["native_tick"]
            if first is None:
                first=tick
            if estimate.get("observed_this_frame"):
                last_observation=tick
        except (ValueError,RuntimeError,AssertionError) as error:
            fault={"native":packet["native_tick"],"error":f"{type(error).__name__}: {error}"}
            break
    driver.pilot.write(drive/"CAUSAL_AUDIT.json",{
        "passed":True,"physical_steps":last,"authority_spans":spans,"minimum_physical_reserve_m":minimum_reserve,
        "maximum_actor_coverage_gap_m":maximum_gap,"verified_sensor_packets":len(packets),
        "actuator_reconstruction_error":replay.maximum_ctrl_error,"approach_prefix_exact":True,
        "first_tracked_native":first,"last_observed_native":last_observation,"tracker_fault":fault,
    })
    driver.pilot.write(drive/"TRAJECTORY_AUDIT.json",{
        "passed":True,"full_stop_native":STOP,"physical_steps":last,"status":result["status"],
    })


if __name__=="__main__":
    main(Path(sys.argv[1]),sys.argv[2])
