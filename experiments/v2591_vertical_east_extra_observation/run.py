"""Add one fully certified east observation block after exact reproduction."""
import gzip
import hashlib
import json
import os
import subprocess
import sys

import numpy as np

from dispatch import ANCHOR,EXP,FLOOR,HERE,KEY,OUT,PRIOR,REFERENCE,ROOT,ROOT_NATIVE,SCREEN,STOP,TRANSFER,load

reference=load(EXP/"v2551_vertical_common_full_stop_departure/run.py","east_refuge_reference")
EXTENSIONS=3
ORIGINAL_END=10915


def stop_certificate(fixed,prod,policy,field,vehicle):
    packet=reference.scan(vehicle)
    root=fixed.live_origin(vehicle,packet["time"])
    code,metrics,raw,initial=prod.trace(root,0.,0.,capture=True)
    assert code==0 and np.isfinite(raw).all()
    poses=np.vstack((initial["state"][:3],raw[:STOP,:3]))
    lower=np.broadcast_to([-5.,.8],(STOP+1,2))
    upper=np.broadcast_to([5.,1.5],(STOP+1,2))
    dynamic=policy.motion_tracker.paired_rectangle_clearance(field,poses,(lower+upper)/2,(upper-lower)/2)
    actor=float(dynamic.min()-(.002+.5*.08))
    static=float(min(metrics[:2])-.002)
    end=raw[STOP-50:STOP]
    settled=bool(np.linalg.norm(end[:,3:5],axis=1).max()<=.03 and abs(end[:,[5,7]]).max()<=.03)
    proof={
        "native":vehicle.count,"static_lower_m":static,"actor_lower_m":actor,"legal":bool(metrics[2]),
        "settled":settled,"admitted":bool(metrics[2] and settled and min(actor,static)>=FLOOR),
        "state_control_sha256":hashlib.sha256(np.ascontiguousarray(raw[:STOP],dtype="<f8").tobytes()).hexdigest(),
    }
    return proof,(vehicle.count,poses,{"lo":lower[:,None,:],"hi":upper[:,None,:]},min(actor,static))


def execute(vehicle,setup,task,modules,base,output,verify,verify_first,authority=None,verify_extended=None):
    driver,dense,fixed,geometry=modules
    anchor=PRIOR/KEY/"REFERENCE/drive"
    setting=base.read(SCREEN/"drive/RESULT.json")
    assert setting["selected_native"]==ROOT_NATIVE
    expected,=[row for row in setting["conditions"][KEY]["trials"] if row["native"]==ROOT_NATIVE]
    assert expected["admitted"]
    public={k:setup[k] for k in ("known","actuator_ids","limits","slew_per_second","dt")}
    import policy
    prod=fixed.ProductionGate(public)
    field=policy.Gate(public).footprint
    opened=0
    with (output/"REFUGE_CERTIFICATES.jsonl").open("x",buffering=1) as stream:
        def emit(row):
            stream.write(json.dumps(row,allow_nan=False)+"\n")

        def verify_approach(begin,end,cert):
            nonlocal opened
            if begin==ROOT_NATIVE:
                assert vehicle.count==ROOT_NATIVE and end==begin+STOP
                reference.scan(vehicle)
                verify(vehicle)
                proof,cert=stop_certificate(fixed,prod,policy,field,vehicle)
                assert proof["state_control_sha256"]==expected["state_control_sha256"]
                assert proof["admitted"] and abs(proof["actor_lower_m"]-expected["actor_lower_m"])<=1e-8
                assert abs(proof["static_lower_m"]-expected["static_lower_m"])<=1e-8
                emit({"type":"first_public_brake","proof":proof})
                opened+=1
            if authority is not None:
                authority(begin,end,cert)

        saved_cap=reference.CAP
        reference.CAP=ROOT_NATIVE-reference.WAIT
        try:
            original_journal=output/"APPROACH_CERTIFICATES.jsonl"
            normal,reason,fault=reference.execute(
                vehicle,setup,task,driver,dense,fixed,geometry,original_journal,
                base.read(anchor/"RESULT.json"),verify_approach,verify_first,
            )
        finally:
            reference.CAP=saved_cap
        assert normal==ROOT_NATIVE and vehicle.count==ROOT_NATIVE+STOP and fault is None and opened==1
        assert reason=="MOVING_HORIZON"
        earlier=(REFERENCE/KEY/"drive/REFERENCE_CERTIFICATES.jsonl").read_text().splitlines()
        same=[line for line in earlier if json.loads(line).get("tick",ROOT_NATIVE)<ROOT_NATIVE]
        reproduced=original_journal.read_text().splitlines()[:-1]
        assert same==reproduced
        status="REFUGE_OBSERVATION_COMPLETE"
        for _ in range(EXTENSIONS):
            begin=vehicle.count
            if begin==ORIGINAL_END:
                assert verify_extended is not None
                verify_extended(vehicle)
            proof,cert=stop_certificate(fixed,prod,policy,field,vehicle)
            emit({"type":"additional_public_brake","proof":proof})
            if not proof["admitted"]:
                status="REFUGE_HOLD_REFUSED"
                break
            if authority is not None:
                authority(begin,begin+STOP,cert)
            reference.advance(vehicle,begin+STOP,(0.,0.))
            reference.scan(vehicle)
            opened+=1
        result={"actual_native":vehicle.count,"matched_approach_native":ROOT_NATIVE,"complete_refuge_brakes":opened,
                "stationary_native_after_approach":vehicle.count-ROOT_NATIVE,"status":status,
                "new_stationary_native":max(0,vehicle.count-ORIGINAL_END)}
        emit(result)
    return result


def match_prefix(vehicle,folder,native):
    assert vehicle.count==native
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as trace:
        assert all(np.array_equal(np.asarray([r[k] for r in vehicle.rows]),trace[k][:native]) for k in trace.files)
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        assert vehicle.sensor_rows==json.load(stream)[:native//5+1]
    with gzip.open(folder/"CONTACTS.json.gz","rt") as stream:
        assert [[list(row) for row in group] for group in vehicle.contacts]==json.load(stream)[:native+1]


def main():
    label,stage=sys.argv[1:]
    assert label.replace("-","_")==KEY and stage=="capture" and os.sched_getaffinity(0)=={2}
    assert os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    scene=load(EXP/"v2522_heldout_dynamic_zero_admission/run.py","east_refuge_scene")
    modules=reference.modules()
    driver=modules[0]
    task,known=(base.read(PRIOR/KEY/name) for name in ("TASK.json","PUBLIC_MAP.json"))
    early=PRIOR/KEY/"REFERENCE/drive/vehicle"
    approach=REFERENCE/KEY/"drive/vehicle"
    drive=OUT/KEY/"drive"
    drive.mkdir(parents=True)
    vehicle=None
    with base.locks():
        for file,sha in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/file).read_bytes()).hexdigest()==sha,file
        try:
            vehicle,_=scene.make_vehicle(driver,drive,task,known)
            setup=base.read(vehicle.out/"SETUP.json")
            assert setup==base.read(approach/"SETUP.json")
            with np.load(approach/"INITIAL_STATE.npz",allow_pickle=False) as saved:
                assert np.array_equal(vehicle.initial,saved["state"])
            def match_approach(actual):
                match_prefix(actual,approach,ROOT_NATIVE)
                match_prefix(actual,TRANSFER/KEY/"drive/vehicle",ROOT_NATIVE)

            result=execute(vehicle,setup,task,modules,base,drive,
                           match_approach,
                           lambda actual:reference.verify_prefix(actual,early),
                           verify_extended=lambda actual:match_prefix(actual,ANCHOR/KEY/"drive/vehicle",ORIGINAL_END))
            stats=vehicle.finish()
            native=result["actual_native"]
            assert native==stats["fully_recorded_native"]==stats["root_guard_native_count"]
            from qualify_capability import replay_capability
            replay=replay_capability(vehicle)
            assert replay["passed"] and replay["replay_native"]==native
            method="VERTICAL-EAST-EXTENDED-OBSERVATION"
            driver.pilot.write(drive/"REPLAY.json",replay)
            driver.pilot.write(drive/"SOURCE_MANIFEST.json",{"remote_source_barrier":True})
            driver.pilot.write(drive/"CAPABILITY_SUMMARY.json",{
                "method":method,"normal_native":native-STOP,"stop_native":STOP,"actual_native":native,
                "recorded_native":native,"bad_contacts":stats["bad_contacts"],
                "minimum_clearance_m":stats["minimum_actual_clearance_m"],
                "live_sensor_packets":len(vehicle.sensor_rows),"solver_calls":result["complete_refuge_brakes"],
            })
            subprocess.run([sys.executable,"-B",str(driver.OLD/"independent_audit.py"),str(drive),method],check=True)
            subprocess.run([sys.executable,"-B",str(HERE/"audit.py"),str(drive),KEY],check=True)
            audit=base.read(drive/"CAUSAL_AUDIT.json")
            driver.pilot.write(drive/"RESULT.json",{
                **result,"passed":True,"physical_steps":native,"stop_native":STOP,
                "classification":"stationary_observation_complete" if result["status"]=="REFUGE_OBSERVATION_COMPLETE"
                else "safety_refusal",
                "terminal_position_m":vehicle.body()[:2],"minimum_clearance_m":stats["minimum_actual_clearance_m"],
                "bad_contacts":stats["bad_contacts"],"replay_error":replay["maximum_qpos_qvel_ctrl_mocap_error"],
                "last_observed_native":audit["last_observed_native"],"cause_new_navigation_steps":0,
            })
        except Exception as error:
            if vehicle is not None:
                vehicle.finish()
            driver.pilot.write(drive/"FAILURE.json",{"error":f"{type(error).__name__}: {error}",
                "physical_steps":None if vehicle is None else vehicle.count})
            raise


if __name__=="__main__":
    main()
