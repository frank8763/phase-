"""Reconstruct the executed commitments and braking authority from the saved tape."""
import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np

from dispatch import EXP,HERE,LATER,PRIOR,REFERENCE,STOP,load

runner=load(HERE/"run.py","committed_suffix_actual_for_audit")
sensor=load(EXP/"v2551_vertical_common_full_stop_departure/audit.py","committed_suffix_sensor_audit")


def main(drive,key):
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
    assert [p["native_tick"] for p in packets]==list(range(0,len(q)+1,5))
    assert trace["clearance"].min()>=.15-1e-8 and trace["self_margin"].min()>=-1e-10
    assert np.linalg.norm(v[-50:,:2],axis=1).max()<=.03 and abs(v[-50:,5]).max()<=.03
    sensor.check_sensor_prefix(packets,setup["actor"],setup,trace,state,exact)
    vehicle=saved.SavedVehicle(trace,state,packets,commands,setup)
    vehicle.adapter=exact.exact_adapter(dense.ref,setup)
    yaw=np.arctan2(2*(q[:,3]*q[:,6]+q[:,4]*q[:,5]),1-2*(q[:,5]**2+q[:,6]**2))
    last=spans=0
    max_gap,min_reserve=0.,float("inf")

    def authority(begin,end,certificate):
        nonlocal last,spans,max_gap,min_reserve
        origin,poses,tube,minimum=certificate
        assert begin==last and origin<=begin<end<=origin+len(poses)-1
        lo,hi=(tube[name] for name in ("lo","hi"))
        stamp=float(clock[origin-1]) if origin else float(state[0])
        truth=exact.actor_at(setup["actor"],stamp+setup["dt"]*np.arange(len(lo)))
        gap=float(np.maximum(lo-truth[:,None],truth[:,None]-hi).max(axis=2).min(axis=1).max())
        predicted=poses[begin-origin+1:end-origin+1]
        delta=predicted[:,2]-yaw[begin:end]
        errors=np.linalg.norm(q[begin:end,:2]-predicted[:,:2],axis=1)+(
            math.hypot(.44,.375)*abs(np.arctan2(np.sin(delta),np.cos(delta))))
        reserve=minimum-.15-float(errors.max())
        assert gap<=1e-7 and reserve>=0,(begin,end,gap,reserve)
        last=end
        spans+=1
        max_gap=max(max_gap,gap)
        min_reserve=min(min_reserve,reserve)

    def match(actual,old,contacts):
        with np.load(old/"NATIVE_TRACE.npz",allow_pickle=False) as anchor:
            assert actual.count==len(anchor["time"])
            assert all(np.array_equal(trace[name][:actual.count],anchor[name]) for name in anchor.files)
        with gzip.open(old/"SENSORS.json.gz","rt") as stream:
            assert actual.sensor_rows==json.load(stream)
        if contacts:
            with gzip.open(old/"CONTACTS.json.gz","rt") as original,gzip.open(folder/"CONTACTS.json.gz","rt") as current:
                assert json.load(current)[:actual.count+1]==json.load(original)

    reconstructed=drive/"RECONSTRUCTED"
    reconstructed.mkdir()
    result=runner.execute(
        vehicle,setup,task,modules,base,key,reconstructed,
        lambda actual:match(actual,REFERENCE/key/"drive/vehicle",True),
        lambda actual:match(actual,LATER/key/"drive/vehicle",True),authority,
        lambda actual:match(actual,PRIOR/key/"REFERENCE/drive/vehicle",False),
    )
    for name in ("MATCHED_PREFIX.jsonl","RESTART_CERTIFICATES.jsonl","SEGMENTS.jsonl"):
        assert (reconstructed/name).read_bytes()==(drive/name).read_bytes()
    assert last==vehicle.count==len(q)==result["actual_native"]
    assert all(row[1:3]==[0.,0.] and not row[5] for row in commands[-STOP:])
    driver.pilot.write(drive/"CAUSAL_AUDIT.json",{
        "passed":True,"physical_steps":last,"authority_spans":spans,
        "minimum_physical_reserve_m":min_reserve,"maximum_actor_coverage_gap_m":max_gap,
        "verified_sensor_packets":len(packets),"actuator_reconstruction_error":vehicle.maximum_ctrl_error,
        "original_late_prefix_exact":True,"independent_process":True,
    })
    driver.pilot.write(drive/"TRAJECTORY_AUDIT.json",{
        "passed":True,"full_stop_native":STOP,"physical_steps":last,"status":result["status"],
    })


if __name__=="__main__":
    main(Path(sys.argv[1]),sys.argv[2])
