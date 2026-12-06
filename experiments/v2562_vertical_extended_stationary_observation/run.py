"""Extend two previously audited physical stationary observation windows."""
import gzip
import hashlib
import json
import os
import subprocess
import sys

import numpy as np

from dispatch import EXP,HERE,OUT,PHASES,PRIOR,ROOT,load

reference = load(EXP/"v2551_vertical_common_full_stop_departure/run.py","stationary_vertical_reference")
steer = reference.steer
BLOCKS = 3


def execute(vehicle,setup,modules,entry,journal,match,authority=None):
    _,dense,fixed,geometry = modules
    public = {name:setup[name] for name in ("known","actuator_ids","limits","slew_per_second","dt")}
    actor = reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
    production = fixed.ProductionGate(public)
    shape = (steer.FORECAST+1,1,2)
    lower = np.broadcast_to([-5.,.8],shape)
    upper = np.broadcast_to([5.,1.5],shape)
    reason = "OBSERVATION_COMPLETE"
    with journal.open("x",buffering=1) as stream:
        for block in range(BLOCKS):
            begin = block*steer.STOP
            assert vehicle.count==begin
            packet = reference.scan(vehicle)
            stripe = {"lo":lower,"hi":upper,"tracked_at_s":packet["time"]}
            proof,_,_,poses,_ = steer.evaluate(production,fixed.live_origin(vehicle,packet["time"]),
                                               (0.,0.),actor,geometry,stripe)
            if block==0:
                assert proof==entry["full_stop"] and proof["admitted"]
            stream.write(json.dumps({"native":begin,"stationary":proof},allow_nan=False)+"\n")
            if not proof["admitted"]:
                reason = "PUBLIC_WAIT_REFUSED"
                break
            end = begin+steer.STOP
            if authority is not None:
                authority(begin,end,poses,proof)
            reference.advance(vehicle,end,(0.,0.))
            reference.scan(vehicle)
            if block==0:
                match(vehicle)
        stream.write(json.dumps({"actual_native":vehicle.count,"termination":reason})+"\n")
    return reason


def compare_prefix(vehicle,folder):
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as data:
        assert vehicle.count==len(data["time"])==steer.STOP
        for name in data.files:
            assert np.array_equal(np.asarray([row[name] for row in vehicle.rows]),data[name]),name
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        assert vehicle.sensor_rows==json.load(stream)
    with gzip.open(folder/"CONTACTS.json.gz","rt") as stream:
        assert [[list(row) for row in group] for group in vehicle.contacts]==json.load(stream)


def main():
    label,stage = sys.argv[1:]
    key = label.replace("-","_")
    assert key in PHASES and stage=="capture" and os.sched_getaffinity(0)=={2}
    assert os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    scene = load(EXP/"v2522_heldout_dynamic_zero_admission/run.py","extended_observation_scene")
    modules = reference.modules()
    driver = modules[0]
    anchor = PRIOR/key
    source = anchor/"REFERENCE/drive"
    task,known = (base.read(anchor/name) for name in ("TASK.json","PUBLIC_MAP.json"))
    drive = OUT/key/"drive"
    drive.mkdir(parents=True)
    vehicle = None
    with base.locks():
        for file,expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/file).read_bytes()).hexdigest()==expected,file
        try:
            vehicle,_ = scene.make_vehicle(driver,drive,task,known)
            setup = base.read(vehicle.out/"SETUP.json")
            assert setup==base.read(source/"vehicle/SETUP.json")
            with np.load(source/"vehicle/INITIAL_STATE.npz",allow_pickle=False) as initial:
                assert np.array_equal(vehicle.initial,initial["state"])
            reason = execute(vehicle,setup,modules,base.read(source/"RESULT.json"),drive/"STATIONARY_CERTIFICATES.jsonl",
                             lambda actual:compare_prefix(actual,source/"vehicle"))
            stats = vehicle.finish()
            native = stats["actual_native"]
            assert native==stats["fully_recorded_native"]==stats["root_guard_native_count"]
            assert native>=steer.STOP and native%steer.STOP==0
            from qualify_capability import replay_capability
            replay = replay_capability(vehicle)
            assert replay["passed"] and replay["replay_native"]==native
            method = "VERTICAL-EXTENDED-STATIONARY-OBSERVATION"
            driver.pilot.write(drive/"REPLAY.json",replay)
            driver.pilot.write(drive/"SOURCE_MANIFEST.json",{"remote_source_barrier":True})
            driver.pilot.write(drive/"CAPABILITY_SUMMARY.json",{
                "method":method,"normal_native":native-steer.STOP,"stop_native":steer.STOP,
                "actual_native":native,"recorded_native":native,"bad_contacts":stats["bad_contacts"],
                "minimum_clearance_m":stats["minimum_actual_clearance_m"],
                "live_sensor_packets":len(vehicle.sensor_rows),"solver_calls":native//steer.STOP,
            })
            subprocess.run([sys.executable,"-B",str(driver.OLD/"independent_audit.py"),str(drive),method],check=True)
            subprocess.run([sys.executable,"-B",str(HERE/"audit.py"),str(drive),key],check=True)
            observation = base.read(drive/"OBSERVATION_AUDIT.json")
            driver.pilot.write(drive/"RESULT.json",{
                "passed":True,"classification":"stationary_observation_complete" if native==BLOCKS*steer.STOP
                else "safety_refusal","termination":reason,"physical_steps":native,
                "additional_stationary_steps":native-steer.STOP,"movement_steps":0,"stop_native":steer.STOP,
                "minimum_clearance_m":stats["minimum_actual_clearance_m"],"bad_contacts":stats["bad_contacts"],
                "replay_error":replay["maximum_qpos_qvel_ctrl_mocap_error"],
                "first_track_native":observation["first_track_native"],
                "tracking_checkpoint_frames":observation["checkpoints"],
            })
        except Exception as error:
            if vehicle is not None:
                vehicle.finish()
            driver.pilot.write(drive/"FAILURE.json",{"error":f"{type(error).__name__}: {error}",
                "physical_steps":None if vehicle is None else vehicle.count})
            raise


if __name__=="__main__":
    main()
