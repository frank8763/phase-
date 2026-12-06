"""Check causal restart decision equivalence on immutable physical records."""
import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np

from dispatch import ANCHOR,EXP,HERE,KEY,PRIOR,load

continuation=load(HERE/"run.py","phase_v2541_restart_driver")
utilities=load(EXP/"v2533_heldout_dynamic_reference_audit_recovery/run.py","phase_v2541_independent_sensor_audit")


def audit(output):
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    saved=load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    driver,dense,fixed,geometry=continuation.modules()
    folder=output/"vehicle"
    task=base.read(PRIOR/KEY/"TASK.json")
    setup,commands=(base.read(folder/name) for name in ("SETUP.json","BODY_COMMANDS.json"))
    actor=setup["actor"]
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        scans=json.load(stream)
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as native,np.load(
        folder/"INITIAL_STATE.npz",allow_pickle=False,
    ) as initial:
        trace=dict(native)
        state=initial["state"]
    q,velocity,clock=(trace[key] for key in ("qpos","qvel","time"))
    assert len(commands)==len(q)
    assert [p["native_tick"] for p in scans]==list(range(0,len(q)+1,5))
    assert float(trace["clearance"].min())>=.15-1e-8 and float(trace["self_margin"].min())>=-1e-10
    assert np.linalg.norm(velocity[-50:,:2],axis=1).max()<=.03 and abs(velocity[-50:,5]).max()<=.03
    utilities.check_sensor_prefix(scans,actor,setup,trace,state,exact)
    vehicle=saved.SavedVehicle(trace,state,scans,commands,setup)
    vehicle.adapter=exact.exact_adapter(dense.ref,setup)
    yaw=np.arctan2(2*(q[:,3]*q[:,6]+q[:,4]*q[:,5]),1-2*(q[:,5]**2+q[:,6]**2))
    last,spans,maximum_gap,minimum_reserve=0,0,0.,float("inf")

    def compare_prefix(v):
        anchor=ANCHOR/KEY/"drive/vehicle"
        with np.load(anchor/"NATIVE_TRACE.npz",allow_pickle=False) as data:
            assert all(np.array_equal(trace[name][:v.count],data[name]) for name in (
                "qpos","qvel","ctrl","mocap_pos","mocap_quat","time"))
        with gzip.open(anchor/"SENSORS.json.gz","rt") as stream:
            assert v.sensor_rows==json.load(stream)

    def check_authority(begin,end,certificate):
        nonlocal last,spans,maximum_gap,minimum_reserve
        origin,poses,tube,minimum,_=certificate
        assert begin==last and origin<=begin<end<=origin+len(poses)-1
        lo,hi=(tube[key] for key in ("lo","hi"))
        time=float(clock[origin-1]) if origin else float(state[0])
        truth=exact.actor_at(actor,time+.01*np.arange(len(lo)))
        gap=float(np.maximum(lo-truth[:,None],truth[:,None]-hi).max(axis=2).min(axis=1).max())
        expected=poses[begin-origin+1:end-origin+1]
        dyaw=expected[:,2]-yaw[begin:end]
        errors=np.linalg.norm(q[begin:end,:2]-expected[:,:2],axis=1)+(
            math.hypot(.44,.375)*abs(np.arctan2(np.sin(dyaw),np.cos(dyaw))))
        remaining=minimum-.15-float(errors.max())
        assert gap<=1e-7 and remaining>=0,(begin,end,gap,remaining)
        maximum_gap=max(maximum_gap,gap)
        minimum_reserve=min(minimum_reserve,remaining)
        last=end
        spans+=1

    scratch=output/"RECONSTRUCTED"
    scratch.mkdir()
    normal,status=continuation.execute(vehicle,setup,task,driver,dense,fixed,geometry,
        scratch/"RESTART_CERTIFICATES.jsonl",base,check_authority,compare_prefix)
    for name in ("MATCHED_PREFIX.jsonl","RESTART_CERTIFICATES.jsonl"):
        assert (scratch/name).read_bytes()==(output/name).read_bytes()
    assert last==len(q)==vehicle.count
    assert last==normal+continuation.STOP if normal>continuation.DEPART else last==continuation.DEPART
    assert all(row[1:3]==[0.,0.] and not row[5] for row in commands[last-continuation.STOP:])
    driver.pilot.write(output/"TRAJECTORY_AUDIT.json",{
        "passed":True,"status":status,"physical_steps":last,"restart_moving_steps":normal-continuation.DEPART,
        "verified_sensor_packets":len(scans),"actor_coverage_gap":maximum_gap,"minimum_clearance_reserve_m":minimum_reserve,
        "spans":spans,"actuator_reconstruction_error":vehicle.maximum_ctrl_error,"original_prefix_exact":True,
    })


if __name__=="__main__":
    audit(Path(sys.argv[1]))
