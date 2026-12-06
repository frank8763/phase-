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

fixed_prefix=load(EXP/"v2539_heldout_dynamic_far_fixed_speed/speed_bank.py","phase_v2539_fixed_speed")
mover=fixed_prefix.mover
steer=mover.certificate
DEPART=6060
STOP=steer.STOP
CAP=100


def prefix_check(old,vehicle):
    with np.load(old/"NATIVE_TRACE.npz",allow_pickle=False) as source:
        assert vehicle.count==DEPART
        for name in ("qpos","qvel","ctrl","mocap_pos","mocap_quat","time"):
            assert np.array_equal(np.asarray([r[name] for r in vehicle.rows]),source[name]),name
    with gzip.open(old/"SENSORS.json.gz","rt") as stream:
        assert vehicle.sensor_rows==json.load(stream)


def execute(vehicle,setup,task,driver,dense,fixed,geometry,journal,base,callback=None,prefix=None):
    qualified=base.read(QUAL/"drive/RESULT.json")["conditions"][KEY]
    end,terminal,fault=fixed_prefix.execute(vehicle,setup,task,driver,dense,fixed,geometry,
                                             journal.with_name("MATCHED_PREFIX.jsonl"),callback)
    assert end+STOP==vehicle.count==DEPART and terminal=="ROUTE_CERTIFICATE_REFUSED" and fault is None
    old=ANCHOR/KEY/"drive"
    assert journal.with_name("MATCHED_PREFIX.jsonl").read_bytes()==(old/"MOVING_CERTIFICATES.jsonl").read_bytes()
    if prefix is not None:
        prefix(vehicle)
    public={key:setup[key] for key in ("known","limits","slew_per_second","actuator_ids","dt")}
    actor=dense.ref.GATES["RP-CCR-AXIS"](public)
    production=fixed.ProductionGate(public)
    observed=0
    last=None
    status="RESTART_WINDOW_COMPLETE"
    error_text=None
    with journal.open("x",buffering=1) as stream:
        while vehicle.count<DEPART+CAP:
            tick=vehicle.count
            scan=mover.packet_at(vehicle)
            try:
                for packet in vehicle.sensor_rows[observed:]:
                    actor.observe({key:packet[key] for key in ("native_tick","xy","yaw","time","ranges")})
                observed=len(vehicle.sensor_rows)
                forecast=actor.bundle()
                if forecast is None:
                    status="RESTART_TRACK_UNAVAILABLE"
                    break
                root=fixed.live_origin(vehicle,scan["time"])
                command=qualified["command"]
                proof,_,_,poses,_=steer.evaluate(production,root,command,actor,geometry,forecast)
            except (AssertionError,RuntimeError,ValueError) as error:
                if last is None:
                    raise
                error_text=f"{type(error).__name__}: {error}"
                status="RESTART_CONTROL_FAULT"
                break
            if tick==DEPART:
                hold,_,_,stop_pose,_=steer.evaluate(production,root,(0.,0.),actor,geometry,forecast)
                assert hold==qualified["checkpoints"][-1]["hold"] and hold["admitted"]
                assert proof==qualified["checkpoints"][-1]["restart"]
                last=(tick,stop_pose,forecast,min(hold["actor_motion_m"],hold["actor_stop_m"],
                     hold["static_motion_m"],hold["static_stop_m"]),"hold")
            stream.write(json.dumps({"tick":tick,"certificate":proof},allow_nan=False)+"\n")
            if not proof["admitted"]:
                status="RESTART_REFUSED"
                break
            lower=min(proof["actor_motion_m"],proof["actor_stop_m"],proof["static_motion_m"],proof["static_stop_m"])
            last=(tick,poses,forecast,lower,"restart")
            if callback is not None:
                callback(tick,tick+steer.PREFIX,last)
            mover.advance(vehicle,tick+steer.PREFIX,command)
        assert last is not None
        normal=vehicle.count
        assert last[0]+(steer.PREFIX if last[-1]=="restart" else 0)==normal
        if callback is not None:
            callback(normal,normal+STOP,last)
        stream.write(json.dumps({"normal_native":normal,"stop_end":normal+STOP,
                                 "added_moving_native":normal-DEPART,"status":status,"fault":error_text})+"\n")
        mover.advance(vehicle,normal+STOP,(0.,0.))
        mover.packet_at(vehicle)
    return normal,status


def main():
    key,stage=sys.argv[1:]
    assert key.replace("-","_")==KEY and stage=="capture" and os.sched_getaffinity(0)=={2}
    assert os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    source=load(EXP/"v2522_heldout_dynamic_zero_admission/run.py","phase_v2522_model_binding")
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    driver,dense,fixed,geometry=mover.modules()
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
            assert stats["root_guard_native_count"]==stats["fully_recorded_native"]==normal+STOP
            from qualify_capability import replay_capability
            replay=replay_capability(vehicle)
            assert replay["passed"] and replay["replay_native"]==normal+STOP
            name="FULL-STOP-DYNAMIC-RESTART"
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
                "exact_history_through_full_stop":DEPART,"additional_moving_native":normal-DEPART,"physical_steps":normal+STOP,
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
