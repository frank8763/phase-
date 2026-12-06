"""Validate time-aligned clearance transfer without modifying the recorded trial."""
import gzip
import hashlib
import json
import math
import os

import numpy as np

from dispatch import EXP,FLOOR,KEY,LATER,OUT,PRIOR,REFERENCE,ROOT,SOURCE,STOP,load

runner=load(EXP/"v2567_vertical_east_committed_suffix/run.py","recorded_east_runner")
PHYSICAL=.15


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    saved=load(EXP/"v2352_online_entry_trace_validation/screen.py")
    sensor=load(EXP/"v2551_vertical_common_full_stop_departure/audit.py","committed_suffix_sensor_recompute")
    modules=runner.reference.modules()
    _,dense,_,_=modules
    import policy
    with base.locks():
        for path,sha in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==sha,path
        old=SOURCE/KEY/"drive"
        folder=old/"vehicle"
        setup,commands=(base.read(folder/name) for name in ("SETUP.json","BODY_COMMANDS.json"))
        task=base.read(PRIOR/KEY/"TASK.json")
        with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
            packets=json.load(stream)
        with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as data,np.load(
            folder/"INITIAL_STATE.npz",allow_pickle=False,
        ) as initial:
            trace,state=dict(data),initial["state"]
        q,v,clock=(trace[k] for k in ("qpos","qvel","time"))
        assert len(commands)==len(q)==22799
        assert [p["native_tick"] for p in packets]==list(range(0,len(q)+1,5))
        assert trace["clearance"].min()>=PHYSICAL-1e-8 and trace["self_margin"].min()>=-1e-10
        assert np.linalg.norm(v[-50:,:2],axis=1).max()<=.03 and abs(v[-50:,5]).max()<=.03
        replay=base.read(old/"REPLAY.json")
        assert replay["passed"] and replay["replay_native"]==len(q) and replay["contact_mismatched_ticks"]==0
        sensor.check_sensor_prefix(packets,setup["actor"],setup,trace,state,exact)
        vehicle=saved.SavedVehicle(trace,state,packets,commands,setup)
        vehicle.adapter=exact.exact_adapter(dense.ref,setup)
        field=policy.Gate(setup).footprint
        yaw=np.arctan2(2*(q[:,3]*q[:,6]+q[:,4]*q[:,5]),1-2*(q[:,5]**2+q[:,6]**2))
        last,spans=0,0
        max_gap,min_reserve=0.,float("inf")
        comparison=[]

        def authority(begin,end,certificate):
            nonlocal last,spans,max_gap,min_reserve
            origin,poses,tube,minimum=certificate
            assert begin==last and origin<=begin<end<=origin+len(poses)-1
            lo,hi=(tube[name] for name in ("lo","hi"))
            stamp=float(clock[origin-1]) if origin else float(state[0])
            truth=exact.actor_at(setup["actor"],stamp+setup["dt"]*np.arange(len(lo)))
            gap=float(np.maximum(lo-truth[:,None],truth[:,None]-hi).max(axis=2).min(axis=1).max())
            portion=slice(begin-origin+1,end-origin+1)
            expected=poses[portion]
            delta=expected[:,2]-yaw[begin:end]
            errors=np.linalg.norm(q[begin:end,:2]-expected[:,:2],axis=1)+(
                math.hypot(.44,.375)*abs(np.arctan2(np.sin(delta),np.cos(delta))))
            scalar=minimum-PHYSICAL-float(errors.max())
            reserve=scalar
            if begin>=13715:
                method="original_scalar"
                if end-begin!=STOP:
                    assert lo.shape==hi.shape==(len(poses),1,2)
                    box_low,box_high=lo[:,0],hi[:,0]
                    static=policy.pose_values(field,poses)-runner.shared.GEOMETRY_PADDING
                    dynamic=policy.motion_tracker.paired_rectangle_clearance(
                        field,poses,(box_low+box_high)/2,(box_high-box_low)/2)-runner.shared.PADDING
                    modeled=np.minimum(static,dynamic)
                    assert abs(float(modeled.min())-minimum)<=1e-10 and minimum>=FLOOR
                    matched=modeled[portion]-PHYSICAL-errors
                    reserve=float(matched.min())
                    i=int(np.argmin(matched))
                    method="native_pointwise"
                    row_extra={"worst_native":begin+i+1,
                               "predicted_clearance_at_worst_m":float(modeled[portion][i]),
                               "pose_error_at_worst_m":float(errors[i])}
                else:
                    row_extra={}
                comparison.append({"begin":begin,"end":end,"method":method,"scalar_reserve_m":scalar,
                                   "supplemental_reserve_m":reserve,"maximum_pose_error_m":float(errors.max()),
                                   "coverage_gap_m":max(0.,gap),**row_extra})
            else:
                assert gap<=1e-7 and scalar>=0,(begin,end,gap,scalar)
            last=end
            spans+=1
            max_gap=max(max_gap,gap)
            min_reserve=min(min_reserve,reserve)

        def match(actual,anchor,contacts):
            with np.load(anchor/"NATIVE_TRACE.npz",allow_pickle=False) as data:
                assert actual.count==len(data["time"])
                assert all(np.array_equal(trace[k][:actual.count],data[k]) for k in data.files)
            with gzip.open(anchor/"SENSORS.json.gz","rt") as stream:
                assert actual.sensor_rows==json.load(stream)
            if contacts:
                with gzip.open(anchor/"CONTACTS.json.gz","rt") as original,gzip.open(
                    folder/"CONTACTS.json.gz","rt",
                ) as current:
                    assert json.load(current)[:actual.count+1]==json.load(original)

        output=OUT/"drive"
        reconstructed=output/"RECONSTRUCTED"
        reconstructed.mkdir(parents=True)
        result=runner.execute(
            vehicle,setup,task,modules,base,KEY,reconstructed,
            lambda actual:match(actual,REFERENCE/KEY/"drive/vehicle",True),
            lambda actual:match(actual,LATER/KEY/"drive/vehicle",True),authority,
            lambda actual:match(actual,PRIOR/KEY/"REFERENCE/drive/vehicle",False),
        )
        for name in ("MATCHED_PREFIX.jsonl","RESTART_CERTIFICATES.jsonl","SEGMENTS.jsonl"):
            assert (reconstructed/name).read_bytes()==(old/name).read_bytes()
        assert last==vehicle.count==len(q)==result["actual_native"]
        assert all(row[1:3]==[0.,0.] and not row[5] for row in commands[-STOP:])
        assert len(comparison)==4 and abs(comparison[0]["scalar_reserve_m"]-(-.02252553515523173))<=1e-10
        distance=math.dist(q[-1,:2],task["goal_xy"])
        heading=abs(math.remainder(float(yaw[-1])-task["goal_yaw"],math.tau))
        speed=float(np.linalg.norm(v[-1,:2]))
        pose=distance<=.45 and heading<=.15 and speed<=.03
        covered=max_gap<=1e-7
        verified=covered and min_reserve>=0 and vehicle.maximum_ctrl_error<=1e-8
        (output/"NATIVE_RESERVES.json").write_text(json.dumps(comparison,indent=2,allow_nan=False)+"\n")
        (output/"RESULT.json").write_text(json.dumps({
            "passed":True,"supplemental_authority_passed":verified,"source_original_classification":"technical_censor",
            "supplemental_pose_criteria_satisfied":pose,"supplemental_strict_arrival_evidence":verified and pose,
            "recorded_source_physical_steps":len(q),"recorded_source_additional_moving_steps":result["additional_moving_native"],
            "terminal_distance_m":distance,"terminal_heading_error_rad":heading,"terminal_translation_m_s":speed,
            "minimum_source_measured_clearance_m":float(trace["clearance"].min()),
            "minimum_supplemental_reserve_m":min_reserve,"maximum_truth_coverage_gap_m":max_gap,
            "verified_authority_spans":spans,"verified_sensor_packets":len(packets),
            "maximum_reconstructed_control_error":vehicle.maximum_ctrl_error,"new_physical_steps":0,"new_formal_outcomes":0,
        },indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
