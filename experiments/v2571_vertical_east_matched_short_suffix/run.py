"""Execute the matching short-bounded suffix with complete live braking checks."""
import hashlib
import json
import os
import subprocess
import sys

import numpy as np

from dispatch import EXP,FLOOR,HERE,KEY,LATER,OUT,PARTITION,PRIOR,REFERENCE,ROOT,STOP,load

prior=load(EXP/"v2560_vertical_causal_refusal_recovery/run.py","committed_suffix_prefix")
control=load(EXP/"v2565_vertical_suffix_control_qualification/run.py","committed_suffix_control")
reference=prior.reference
shared=control.shared


def advance(vehicle,requests):
    for speed,yaw_rate in requests:
        if vehicle.count%5==0:
            reference.scan(vehicle)
        vehicle.step(float(speed),float(yaw_rate),False)
    if vehicle.count%5==0:
        reference.scan(vehicle)


def digest(values):
    return hashlib.sha256(np.ascontiguousarray(values,dtype="<f8").tobytes()).hexdigest()


def certificate(policy,field,poses,bounds,origin,legal,static):
    lo,hi=bounds
    assert poses.shape==(len(lo),3) and lo.shape==hi.shape
    dynamic=policy.motion_tracker.paired_rectangle_clearance(field,poses,(lo+hi)/2,(hi-lo)/2)-shared.PADDING
    actor_min=float(dynamic.min())
    minimum=min(static,actor_min)
    proof={"native":origin,"predicted_steps":len(poses)-1,"static_lower_m":static,"actor_lower_m":actor_min,
           "legal":bool(legal),"admitted":bool(legal and minimum>=FLOOR),"pose_sha256":digest(poses),
           "outer_lower_sha256":digest(lo),"outer_upper_sha256":digest(hi)}
    return proof,(origin,poses,{"lo":lo[:,None,:],"hi":hi[:,None,:]},minimum)


def zero_proof(prod,policy,field,root,bounds):
    code,metrics,raw,initial=prod.trace(root,0.,0.,capture=True)
    assert code==0 and np.isfinite(raw).all()
    poses=np.vstack((initial["state"][:3],raw[:STOP,:3]))
    return certificate(policy,field,poses,bounds,root["native_tick"],bool(metrics[2]),
                       float(min(metrics[:2])-shared.GEOMETRY_PADDING))


def sequence_proof(fixed,exact,public,policy,field,root,bounds,commands):
    initial=fixed.rpccr_pose.initial(root)
    initial["state"][4]=root["lateral_m_s"]
    predictor=control.predictor(fixed,exact,public,initial)
    states,controls=[predictor.state.copy()],[]
    assert len(commands)>STOP and np.all(commands[-STOP:]==0.)
    for speed,yaw_rate in commands:
        assert 0.<=speed<=.1 and abs(yaw_rate)<=speed/1.32+1e-12
        state,ctrl=predictor.step(float(speed),float(yaw_rate))
        states.append(state)
        controls.append(ctrl)
    states,controls=np.asarray(states),np.asarray(controls)
    legal=control.legal_state(states,controls,initial["last_ctrl"],public)
    poses=states[:,:3]
    static=float(policy.pose_values(field,poses).min()-shared.GEOMETRY_PADDING)
    proof,authority=certificate(policy,field,poses,bounds,root["native_tick"],legal,static)
    proof["controls_sha256"]=digest(controls)
    return proof,authority,states


def execute(vehicle,setup,task,modules,base,key,output,verify_old,verify_late,authority=None,verify_wait=None):
    driver,dense,fixed,_=modules
    prior_result=prior.execute(vehicle,setup,task,modules,base,key,output,verify_old,authority,verify_wait)
    old=LATER/key/"drive"
    for name in ("MATCHED_PREFIX.jsonl","RESTART_CERTIFICATES.jsonl"):
        assert (output/name).read_bytes()==(old/name).read_bytes(),name
    assert prior_result["status"]=="DEPARTURE_CAP" and prior_result["fault"] is None
    verify_late(vehicle)
    plan_result=base.read(PARTITION/"drive/RESULT.json")["conditions"][key]
    bound=vehicle.count
    assert bound==plan_result["actual_stopped_native"]==13715
    knots=plan_result["selected"]["knots_native"]
    assert knots==[0,3400,6800,6884]
    knots=list(range(0,knots[-1],5))+[knots[-1]]
    with np.load(PARTITION/"drive"/(key+"_MODELED_PLAN.npz"),allow_pickle=False) as package:
        plan={name:package[name] for name in ("states","requests","actor_lower","actor_upper")}
    requests=plan["requests"]
    assert requests.shape==(knots[-1]+STOP,2) and np.all(requests[-STOP:]==0.)
    public={k:setup[k] for k in ("known","actuator_ids","limits","slew_per_second","dt")}
    import policy
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    periodic=load(EXP/"v2361_crossing_periodic_constraint_tube/tube.py")
    actor=reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
    _,history,fault=control.geometry_screen.phase_history(actor,vehicle.sensor_rows)
    assert fault is None
    epoch=vehicle.sensor_rows[-1]["time"]
    ages=np.arange(len(requests)+1)*shared.DT
    lo,hi=shared.hull(actor,history,epoch,ages,periodic,policy.union_belief)["periodic_history"]
    assert np.array_equal(lo,plan["actor_lower"]) and np.array_equal(hi,plan["actor_upper"])
    prod=fixed.ProductionGate(public)
    field=policy.Gate(public).footprint
    retained=None
    completed=0
    termination="COMMITTED_SUFFIX_COMPLETE"
    with (output/"SEGMENTS.jsonl").open("x",buffering=1) as stream:
        def emit(row):
            stream.write(json.dumps(row,allow_nan=False)+"\n")
        for i,begin in enumerate(knots):
            assert vehicle.count==bound+begin
            root=fixed.live_origin(vehicle,epoch+begin*shared.DT)
            hold,hold_cert=zero_proof(prod,policy,field,root,(lo[begin:begin+STOP+1],hi[begin:begin+STOP+1]))
            if i==0:
                old_start=plan_result["start_brake"]
                assert hold["admitted"] and abs(hold["static_lower_m"]-old_start["static_lower_m"])<=1e-8
                assert abs(hold["actor_lower_m"]-old_start["actor_lower_m"])<=1e-8
            emit({"kind":"ZERO","relative_native":begin,"proof":hold})
            if not hold["admitted"]:
                termination="NEW_BRAKE_REFUSED"
                break
            retained=hold_cert
            if i==len(knots)-1:
                break
            end=knots[i+1]
            scheduled=np.vstack((requests[begin:end],np.zeros((STOP,2))))
            proof,cert,states=sequence_proof(fixed,exact,public,policy,field,root,
                                           (lo[begin:end+STOP+1],hi[begin:end+STOP+1]),scheduled)
            if i==0:
                error=float(np.max(abs(states[:end+1]-plan["states"][:end+1])))
                assert error<=1e-8,error
            emit({"kind":"BLOCK","relative_start":begin,"relative_end":end,"proof":proof})
            if not proof["admitted"]:
                termination="COMMITTED_BLOCK_REFUSED"
                break
            if authority is not None:
                authority(vehicle.count,bound+end,cert)
            advance(vehicle,requests[begin:end])
            retained=cert
            completed+=1
        normal=vehicle.count
        assert retained is not None and retained[0]<=normal
        if authority is not None:
            authority(normal,normal+STOP,retained)
        advance(vehicle,np.zeros((STOP,2)))
        result={"matched_late_prefix_native":bound,"additional_moving_native":normal-bound,
                "actual_native":vehicle.count,"additional_blocks":completed,"status":termination}
        emit(result)
    return result


def main():
    label,stage=sys.argv[1:]
    assert label.replace("-","_")==KEY and stage=="capture" and os.sched_getaffinity(0)=={2}
    assert os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    scene=load(EXP/"v2522_heldout_dynamic_zero_admission/run.py","committed_suffix_actual_scene")
    modules=reference.modules()
    driver=modules[0]
    task,known=(base.read(PRIOR/KEY/name) for name in ("TASK.json","PUBLIC_MAP.json"))
    early=REFERENCE/KEY/"drive/vehicle"
    late=LATER/KEY/"drive/vehicle"
    initial=PRIOR/KEY/"REFERENCE/drive/vehicle"
    drive=OUT/KEY/"drive"
    drive.mkdir(parents=True)
    vehicle=None
    with base.locks():
        for file,expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/file).read_bytes()).hexdigest()==expected,file
        try:
            vehicle,_=scene.make_vehicle(driver,drive,task,known)
            setup=base.read(vehicle.out/"SETUP.json")
            assert setup==base.read(late/"SETUP.json")
            with np.load(late/"INITIAL_STATE.npz",allow_pickle=False) as expected:
                assert np.array_equal(vehicle.initial,expected["state"])
            result=execute(vehicle,setup,task,modules,base,KEY,drive,
                           lambda actual:prior.compare_history(actual,early),
                           lambda actual:prior.compare_history(actual,late),
                           verify_wait=lambda actual:reference.verify_prefix(actual,initial))
            stats=vehicle.finish()
            native=result["actual_native"]
            assert native==stats["fully_recorded_native"]==stats["root_guard_native_count"]
            from qualify_capability import replay_capability
            replay=replay_capability(vehicle)
            assert replay["passed"] and replay["replay_native"]==native
            method="VERTICAL-CAUSAL-FIVE-STEP-SUFFIX"
            driver.pilot.write(drive/"REPLAY.json",replay)
            driver.pilot.write(drive/"SOURCE_MANIFEST.json",{"remote_source_barrier":True})
            driver.pilot.write(drive/"CAPABILITY_SUMMARY.json",{
                "method":method,"normal_native":native-STOP,"stop_native":STOP,"actual_native":native,
                "recorded_native":native,"bad_contacts":stats["bad_contacts"],"minimum_clearance_m":stats["minimum_actual_clearance_m"],
                "live_sensor_packets":len(vehicle.sensor_rows),"solver_calls":result["additional_blocks"],
            })
            subprocess.run([sys.executable,"-B",str(driver.OLD/"independent_audit.py"),str(drive),method],check=True)
            subprocess.run([sys.executable,"-B",str(HERE/"audit.py"),str(drive),KEY],check=True)
            distance,heading=reference.distance(vehicle,task)
            arrived=distance<=.45 and heading<=.15 and stats["final_translation_speed_m_s"]<=.03
            outcome="strict_arrival" if arrived else (
                "other_nonarrival" if result["status"]=="COMMITTED_SUFFIX_COMPLETE" else "safety_refusal")
            driver.pilot.write(drive/"RESULT.json",{
                **result,"passed":True,"classification":outcome,"physical_steps":native,"stop_native":STOP,
                "terminal_distance_m":distance,"heading_error_rad":heading,"minimum_clearance_m":stats["minimum_actual_clearance_m"],
                "bad_contacts":stats["bad_contacts"],"replay_error":replay["maximum_qpos_qvel_ctrl_mocap_error"],
            })
        except Exception as error:
            if vehicle is not None:
                vehicle.finish()
            driver.pilot.write(drive/"FAILURE.json",{
                "error":f"{type(error).__name__}: {error}","physical_steps":None if vehicle is None else vehicle.count,
            })
            raise


if __name__=="__main__":
    main()
