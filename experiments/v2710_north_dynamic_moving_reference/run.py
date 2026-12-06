"""Reproduce the stationary histories and drive the frozen north reference."""
import gzip
import hashlib
import json
import math
import os
import subprocess
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP,HERE,OUT,PRIOR,REQUESTS,ROOT,STATIC,STRIP,TRACE,load

steer=load(EXP/"v2531_heldout_dynamic_steering_gate/steering_certificate.py")
rotate=load(EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py")
WAIT,CAP,STOP=2200,12800,steer.STOP
HOLD=(0,1000,2000,WAIT)


def modules():
    driver=load(EXP/"v2330_static_terminal_alignment/paired_drive.py")
    dense=load(EXP/"v2390_dense_causal_prospective/run.py")
    fixed=load(EXP/"v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT=STATIC
    guard=load(EXP/"v2305_crossing_brake/screen.py")
    from policy import motion_tracker
    return driver,dense,fixed,SimpleNamespace(GEOMETRY=guard,motion_tracker=motion_tracker)


def scan(vehicle):
    prior=vehicle.sensor_rows
    return prior[-1] if prior and prior[-1]["native_tick"]==vehicle.count else vehicle.scan()


def advance(vehicle,end,command):
    while vehicle.count<end:
        if not vehicle.count%steer.PREFIX:
            scan(vehicle)
        vehicle.step(*command,False)


def distance(vehicle,task):
    x,y,yaw,*_=vehicle.body()
    return math.dist((x,y),task["goal_xy"]),abs(math.remainder(yaw-task["goal_yaw"],math.tau))


def execute(vehicle,setup,task,driver,dense,fixed,geometry,output,entry,callback=None,matched_prefix=None):
    public={key:setup[key] for key in ("known","actuator_ids","limits","slew_per_second","dt")}
    gate=rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
    predictor=fixed.ProductionGate(public)
    shape=(steer.FORECAST+1,1,2)
    lo=np.broadcast_to([-5.,STRIP[0]],shape)
    hi=np.broadcast_to([5.,STRIP[1]],shape)
    fallback=None
    reason,fault="MOVING_HORIZON",None
    requests=np.asarray(json.loads(REQUESTS.read_bytes()))
    assert requests.shape==(CAP+STOP,2) and np.all(requests[-STOP:]==0.)
    blocks=requests[:CAP].reshape(-1,steer.PREFIX,2)
    assert np.all(blocks==blocks[:,:1,:]) and np.all(blocks[:,:,0]>0.)
    seen=0

    def certify(tick,command,forecast):
        stamp=scan(vehicle)["time"]
        if forecast is None:
            forecast={"lo":lo,"hi":hi,"tracked_at_s":stamp}
        proof,_,_,poses,_=steer.evaluate(
            predictor,fixed.live_origin(vehicle,stamp),command,gate,geometry,forecast)
        lower=min(proof[k] for k in ("static_motion_m","static_stop_m","actor_motion_m","actor_stop_m"))
        return proof,(tick,poses,forecast,lower)

    with output.open("x",buffering=1) as stream:
        def emit(row):
            stream.write(json.dumps(row,allow_nan=False)+"\n")

        for i,tick in enumerate(HOLD):
            assert tick==vehicle.count
            proof,c=certify(tick,(0.,0.),None)
            if tick==0:
                assert proof==entry["full_stop"]
            emit({"tick":tick,"kind":"WAIT","proof":proof})
            if not proof["admitted"]:
                reason="PUBLIC_HOLD_REFUSED"
                break
            fallback=(c,tick)
            if tick<WAIT:
                end=HOLD[i+1]
                if callback is not None:
                    callback(tick,end,c)
                advance(vehicle,end,(0.,0.))
        if reason!="PUBLIC_HOLD_REFUSED":
            if matched_prefix is not None:
                matched_prefix(vehicle)
            while vehicle.count<WAIT+CAP:
                tick=vehicle.count
                scan(vehicle)
                remaining,heading=distance(vehicle,task)
                if remaining<=task["pose_stop_radius_m"] and heading<=.15:
                    reason="POSE_STOP_TRIGGER"
                    break
                try:
                    for p in vehicle.sensor_rows[seen:]:
                        gate.observe({k:p[k] for k in ("native_tick","time","xy","yaw","ranges")})
                    seen=len(vehicle.sensor_rows)
                    forecast=gate.bundle()
                    v,w=map(float,requests[tick-WAIT])
                    proof,c=certify(tick,(v,w),forecast)
                except (ValueError,RuntimeError,AssertionError) as error:
                    fault=f"{type(error).__name__}: {error}"
                    reason="FORECAST_OR_PREDICTOR_FAULT"
                    break
                emit({"tick":tick,"kind":"MOVE","outer":"causal" if forecast is not None else "public_strip",
                      "proof":proof})
                if not proof["admitted"]:
                    reason="MOTION_CERTIFICATE_REFUSED"
                    break
                new_end=tick+steer.PREFIX
                fallback=(c,new_end)
                if callback is not None:
                    callback(tick,new_end,c)
                advance(vehicle,new_end,(v,w))
        assert fallback is not None
        certificate,normal=fallback
        end=normal+STOP
        assert vehicle.count<end
        if callback is not None:
            callback(vehicle.count,end,certificate)
        emit({"normal_native":normal,"stop_end":end,"reason":reason,"fault":fault})
        advance(vehicle,end,(0.,0.))
        scan(vehicle)
    return normal,reason,fault


def verify_prefix(vehicle,source):
    with np.load(source/"NATIVE_TRACE.npz",allow_pickle=False) as data:
        for name in ("qpos","qvel","ctrl","mocap_pos","mocap_quat","time"):
            measured=np.asarray([row[name] for row in vehicle.rows[:2200]])
            assert np.array_equal(measured,data[name]),name
    with gzip.open(source/"SENSORS.json.gz","rt") as stream:
        packets=json.load(stream)
        assert len(packets)==441 and vehicle.sensor_rows[:len(packets)]==packets
    with gzip.open(source/"CONTACTS.json.gz","rt") as stream:
        contacts=json.load(stream)
        assert json.loads(json.dumps(vehicle.contacts[:WAIT+1]))==contacts


def main():
    key,stage=sys.argv[1:]
    key=key.replace("-","_")
    assert stage=="capture" and os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    scene=load(EXP/PRIOR.name/"scene.py","phase_v2710_north_actor_model")
    driver,dense,fixed,geometry=modules()
    slot=PRIOR/key
    entry=TRACE[key]
    task,known=(base.read(slot/name) for name in ("TASK.json","PUBLIC_MAP.json"))
    scope=OUT/key/"drive"
    scope.mkdir(parents=True)
    vehicle=None
    with base.locks():
        for path,expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==expected,path
        try:
            vehicle,_=scene.make_vehicle(driver,scope,task,known)
            setup=base.read(vehicle.out/"SETUP.json")
            assert setup==base.read(entry/"vehicle/SETUP.json")
            with np.load(entry/"vehicle/INITIAL_STATE.npz",allow_pickle=False) as initial:
                assert np.array_equal(vehicle.initial,initial["state"])
            with gzip.open(entry/"vehicle/SENSORS.json.gz","rt") as stream:
                packet=json.load(stream)[0]
            assert scan(vehicle)==packet
            public_task={name:task[name] for name in ("goal_xy","goal_yaw","pose_stop_radius_m")}
            n,reason,fault=execute(vehicle,setup,public_task,driver,dense,fixed,geometry,
                    scope/"REFERENCE_CERTIFICATES.jsonl",base.read(slot/"REFERENCE/drive/RESULT.json"),
                    matched_prefix=lambda actual:verify_prefix(actual,entry/"vehicle"))
            verify_prefix(vehicle,entry/"vehicle")
            stats=vehicle.finish()
            assert n+STOP==stats["fully_recorded_native"]==stats["root_guard_native_count"]
            from qualify_capability import replay_capability
            replay=replay_capability(vehicle)
            assert replay["passed"] and replay["replay_native"]==n+STOP
            assert replay["maximum_qpos_qvel_ctrl_mocap_error"]==0.
            method="NORTH-DYNAMIC-REFERENCE"
            driver.pilot.write(scope/"REPLAY.json",replay)
            driver.pilot.write(scope/"SOURCE_MANIFEST.json",{"remote_source_barrier":True})
            driver.pilot.write(scope/"CAPABILITY_SUMMARY.json",{"method":method,"normal_native":n,
                "stop_native":STOP,"actual_native":stats["actual_native"],"recorded_native":stats["fully_recorded_native"],
                "bad_contacts":stats["bad_contacts"],"minimum_clearance_m":stats["minimum_actual_clearance_m"],
                "live_sensor_packets":len(vehicle.sensor_rows),"solver_calls":0})
            subprocess.run([sys.executable,"-B",str(driver.OLD/"independent_audit.py"),str(scope),method],check=True)
            subprocess.run([sys.executable,"-B",str(HERE/"audit.py"),str(scope),key],check=True)
            end,heading=distance(vehicle,task)
            arrived=end<=.45 and heading<=.15 and stats["final_translation_speed_m_s"]<=.03
            outcome="technical_censor" if fault else (
                "strict_arrival" if arrived else "safety_refusal" if "REFUSED" in reason else "other_nonarrival")
            driver.pilot.write(scope/"RESULT.json",{"passed":True,"classification":outcome,"termination":reason,
                "physical_steps":n+STOP,"movement_native":max(0,n-WAIT),"matched_physical_stop_history":2200,"stop_native":STOP,"terminal_distance_m":end,
                "heading_error_rad":heading,"minimum_clearance_m":stats["minimum_actual_clearance_m"],
                "bad_contacts":stats["bad_contacts"],"replay_error":replay["maximum_qpos_qvel_ctrl_mocap_error"]})
        except Exception as error:
            if vehicle is not None:
                vehicle.finish()
            driver.pilot.write(scope/"FAILURE.json",{"error":f"{type(error).__name__}: {error}",
                "physical_steps":None if vehicle is None else vehicle.count})
            raise


if __name__=="__main__":
    main()
