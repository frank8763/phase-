"""Cross-checked physical continuation from the matched full-stop history."""
import gzip
import hashlib
import json
import math
import os
import subprocess
import sys

import numpy as np

from dispatch import ANCHOR,EXP,HERE,KEY,OUT,PRIOR,QUAL,ROOT,load

refresh=load(EXP/"v2535_heldout_dynamic_live_periodic_refresh/refresh.py","phase_v2535_refresh_binding")
mover=refresh.mover
steer=mover.certificate
OLD_STOP=6065
HOLD_ROOT=4865
DEPART=7065
STOP=steer.STOP
CAP=100


def modules():
    refresh.bind(KEY)
    return mover.modules()


def prefix_check(old,vehicle):
    with np.load(old/"NATIVE_TRACE.npz",allow_pickle=False) as source:
        assert vehicle.count==OLD_STOP
        for name in ("qpos","qvel","ctrl","mocap_pos","mocap_quat","time"):
            assert np.array_equal(np.asarray([r[name] for r in vehicle.rows]),source[name]),name
    with gzip.open(old/"SENSORS.json.gz","rt") as stream:
        assert vehicle.sensor_rows==json.load(stream)


def execute(vehicle,setup,task,driver,dense,fixed,geometry,journal,base,callback=None,prefix=None):
    qualified=base.read(QUAL/"drive/RESULT.json")["conditions"][KEY]
    end,terminal,fault=mover.execute(vehicle,setup,task,driver,dense,fixed,geometry,
                                      journal.with_name("MATCHED_PREFIX.jsonl"),callback)
    assert end+STOP==vehicle.count==OLD_STOP and terminal=="ROUTE_CERTIFICATE_REFUSED" and fault is None
    old=ANCHOR/KEY/"drive"
    assert journal.with_name("MATCHED_PREFIX.jsonl").read_bytes()==(old/"MOVING_CERTIFICATES.jsonl").read_bytes()
    if prefix is not None:
        prefix(vehicle)
    public={name:setup[name] for name in ("known","limits","slew_per_second","actuator_ids","dt")}
    actor=dense.ref.GATES["RP-CCR-AXIS"](public)
    production=fixed.ProductionGate(public)
    saved=load(EXP/"v2352_online_entry_trace_validation/screen.py","phase_v2543_saved_vehicle")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py","phase_v2543_allocator")
    directory=old/"vehicle"
    with np.load(directory/"NATIVE_TRACE.npz",allow_pickle=False) as data, np.load(
        directory/"INITIAL_STATE.npz",allow_pickle=False,
    ) as initial:
        trace={name:data[name] for name in ("qpos","qvel","ctrl")}
        initial_state=initial["state"]
    commands=base.read(directory/"BODY_COMMANDS.json")
    history=vehicle.sensor_rows[:HOLD_ROOT//5+1]
    stored=saved.SavedVehicle(trace,initial_state,history,commands,public)
    stored.adapter=exact.exact_adapter(dense.ref,public)
    for command in commands[:HOLD_ROOT]:
        stored.step(command[1],command[2],command[5])

    def observe(packets):
        for packet in packets:
            actor.observe({key:packet[key] for key in ("native_tick","xy","yaw","time","ranges")})

    def authority(tick,poses,forecast,proof,label):
        lower=min(proof[key] for key in ("actor_motion_m","actor_stop_m","static_motion_m","static_stop_m"))
        return tick,poses,forecast,lower,label

    observe(history)
    root=fixed.live_origin(stored,history[-1]["time"])
    assert root["native_tick"]==HOLD_ROOT
    grip=actor.bundle()
    hold,_,_,poses,_=steer.evaluate(production,root,(0.,0.),actor,geometry,grip)
    preregistered=next(value for value in qualified["checkpoints"] if value["native"]==HOLD_ROOT)
    assert hold==preregistered["hold"] and preregistered["hold_qualified"] and hold["admitted"]
    assert HOLD_ROOT+STOP==DEPART
    lease=authority(HOLD_ROOT,poses,grip,hold,"early_hold")
    if callback is not None:
        callback(OLD_STOP,DEPART,lease)
    mover.advance(vehicle,DEPART,(0.,0.))
    observed=len(history)
    last=None
    status="RESTART_WINDOW_COMPLETE"
    error_text=None
    with journal.open("x",buffering=1) as stream:
        stream.write(json.dumps({"tick":HOLD_ROOT,"certificate":hold,
                                 "hold_end":DEPART,"kind":"EARLY_RENEWAL"},allow_nan=False)+"\n")
        while vehicle.count<DEPART+CAP:
            tick=vehicle.count
            scan=mover.packet_at(vehicle)
            try:
                observe(vehicle.sensor_rows[observed:])
                observed=len(vehicle.sensor_rows)
                forecast=actor.bundle()
                if forecast is None:
                    status="RESTART_TRACK_UNAVAILABLE"
                    break
                root=fixed.live_origin(vehicle,scan["time"])
                go,_,_,predicted,_=steer.evaluate(production,root,qualified["command"],actor,geometry,forecast)
                standing=None
                if tick==DEPART:
                    standing=steer.evaluate(production,root,(0.,0.),actor,geometry,forecast)[0]
            except (AssertionError,RuntimeError,ValueError) as error:
                error_text=f"{type(error).__name__}: {error}"
                status="RESTART_CONTROL_FAULT"
                break
            stream.write(json.dumps({"tick":tick,"certificate":go,"hold_at_departure":standing},
                                    allow_nan=False)+"\n")
            if not go["admitted"] or standing is not None and not standing["admitted"]:
                status="RESTART_REFUSED"
                break
            last=authority(tick,predicted,forecast,go,"restart")
            if callback is not None:
                callback(tick,tick+steer.PREFIX,last)
            mover.advance(vehicle,tick+steer.PREFIX,qualified["command"])
        normal=vehicle.count
        if last is not None:
            assert last[0]+steer.PREFIX==normal
            if callback is not None:
                callback(normal,normal+STOP,last)
            mover.advance(vehicle,normal+STOP,(0.,0.))
        else:
            assert normal==DEPART and status!="RESTART_WINDOW_COMPLETE"
        mover.packet_at(vehicle)
        stream.write(json.dumps({"normal_native":normal,"stop_end":vehicle.count,
                                 "added_moving_native":normal-DEPART,"status":status,"fault":error_text})+"\n")
    return normal,status


def main():
    key,stage=sys.argv[1:]
    assert key.replace("-","_")==KEY and stage=="capture" and os.sched_getaffinity(0)=={2}
    assert os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    source=load(EXP/"v2522_heldout_dynamic_zero_admission/run.py","phase_v2522_model_binding")
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    driver,dense,fixed,geometry=modules()
    output=OUT/KEY/"drive"
    output.mkdir(parents=True)
    vehicle=None
    with base.locks():
        for relative,expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/relative).read_bytes()).hexdigest()==expected,relative
        try:
            parent=PRIOR/KEY
            task,known=(base.read(parent/name) for name in ("TASK.json","PUBLIC_MAP.json"))
            vehicle,_=source.make_vehicle(driver,output,task,known)
            anchor=ANCHOR/KEY/"drive/vehicle"
            setup=base.read(vehicle.out/"SETUP.json")
            assert setup==base.read(anchor/"SETUP.json")
            with np.load(anchor/"INITIAL_STATE.npz",allow_pickle=False) as data:
                assert np.array_equal(vehicle.initial,data["state"])
            normal,status=execute(vehicle,setup,task,driver,dense,fixed,geometry,
                output/"RESTART_CERTIFICATES.jsonl",base,prefix=lambda v:prefix_check(anchor,v))
            stats=vehicle.finish()
            assert stats["root_guard_native_count"]==stats["fully_recorded_native"]==vehicle.count
            from qualify_capability import replay_capability
            replay=replay_capability(vehicle)
            assert replay["passed"] and replay["replay_native"]==vehicle.count
            name="EARLY-HOLD-RENEWAL"
            driver.pilot.write(output/"REPLAY.json",replay)
            driver.pilot.write(output/"SOURCE_MANIFEST.json",{"remote_source_barrier":True})
            driver.pilot.write(output/"CAPABILITY_SUMMARY.json",{"method":name,"normal_native":normal,
                "stop_native":STOP,"actual_native":stats["actual_native"],"recorded_native":stats["fully_recorded_native"],
                "bad_contacts":stats["bad_contacts"],"minimum_clearance_m":stats["minimum_actual_clearance_m"],
                "live_sensor_packets":len(vehicle.sensor_rows),"solver_calls":(normal-DEPART)//5})
            subprocess.run([sys.executable,"-B",str(driver.OLD/"independent_audit.py"),str(output),name],check=True)
            subprocess.run([sys.executable,"-B",str(HERE/"audit_restart.py"),str(output)],check=True)
            distance=stats["goal_distance_m"]
            heading=abs(math.remainder(vehicle.body()[2]-task["goal_yaw"],math.tau))
            classification="technical_censor" if status=="RESTART_CONTROL_FAULT" else "strict_arrival" if distance<=.45 and heading<=.15 and stats["final_translation_speed_m_s"]<=.03 else (
                "safety_refusal" if status in ("RESTART_REFUSED","RESTART_TRACK_UNAVAILABLE") else "other_nonarrival")
            driver.pilot.write(output/"RESULT.json",{"passed":True,"classification":classification,"termination":status,
                "exact_history_through_full_stop":OLD_STOP,"additional_wait_native":DEPART-OLD_STOP,
                "additional_moving_native":normal-DEPART,"physical_steps":vehicle.count,
                "stop_native":STOP,"goal_distance_m":distance,"minimum_clearance_m":stats["minimum_actual_clearance_m"],
                "bad_contacts":stats["bad_contacts"],"replay_error":replay["maximum_qpos_qvel_ctrl_mocap_error"]})
        except Exception as error:
            if vehicle is not None:
                vehicle.finish()
            driver.pilot.write(output/"FAILURE.json",{"error":f"{type(error).__name__}: {error}",
                "physical_steps":None if vehicle is None else vehicle.count})
            raise


if __name__=="__main__":
    main()
