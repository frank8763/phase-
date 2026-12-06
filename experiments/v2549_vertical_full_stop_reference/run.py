"""Qualify the newly registered horizontal moving actor at the actual root."""
import gzip
import json
import os
import subprocess
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP,HERE,MEASURED,OUT,ROOT,STATIC,load
HorizontalGate=load(EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py").HorizontalGate


def rotation_check(base,dense):
    setup=base.read(MEASURED/"vehicle/SETUP.json")
    with gzip.open(MEASURED/"vehicle/SENSORS.json.gz","rt") as stream:
        packets=json.load(stream)[:561]
    known=setup["known"]
    horizontal={**setup,"known":{**known,
        "known_rectangles":[[y,-x,hy,hx] for x,y,hx,hy in known["known_rectangles"]],
        "known_circles":[[y,-x,r] for x,y,r in known["known_circles"]]}}
    factory=dense.ref.GATES["RP-CCR-AXIS"]
    direct=factory(setup)
    adapted=HorizontalGate(factory,horizontal)
    for packet in packets:
        scan={key:packet[key] for key in ("native_tick","time","xy","yaw","ranges")}
        x,y=scan["xy"]
        direct.observe(scan)
        adapted.observe({**scan,"xy":[y,-x],"yaw":scan["yaw"]-np.pi/2})
    before=direct.bundle()
    after=adapted.bundle()
    assert before is not None and after is not None
    # Transform the actual horizontal result back to the original vertical frame.
    lo=np.stack((-after["hi"][:,:,1],after["lo"][:,:,0]),axis=2)
    hi=np.stack((-after["lo"][:,:,1],after["hi"][:,:,0]),axis=2)
    difference=max(float(np.max(abs(lo-before["lo"]))),float(np.max(abs(hi-before["hi"]))))
    assert difference<=1e-8,difference
    return difference


def main():
    key,stage=sys.argv[1:]
    key=key.replace("-","_")
    assert stage=="measure" and os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    driver=load(EXP/"v2330_static_terminal_alignment/paired_drive.py")
    dense=load(EXP/"v2390_dense_causal_prospective/run.py")
    fixed=load(EXP/"v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT=STATIC
    scene=load(EXP/"v2522_heldout_dynamic_zero_admission/run.py","phase_v2522_scene_factory")
    steering=load(EXP/"v2531_heldout_dynamic_steering_gate/steering_certificate.py")
    guard=load(EXP/"v2305_crossing_brake/screen.py")
    from policy import motion_tracker
    geometry=SimpleNamespace(GEOMETRY=guard,motion_tracker=motion_tracker)
    scope=OUT/key
    task,known=(base.read(scope/name) for name in ("TASK.json","PUBLIC_MAP.json"))
    drive=scope/"REFERENCE/drive"
    drive.mkdir(parents=True)
    with base.locks():
        assert all(driver.pilot.sha(ROOT/name)==sha for name,sha in base.read(OUT/"SOURCE_READBACK.json")["files"].items())
        equivariance=rotation_check(base,dense)
        vehicle,changes=scene.make_vehicle(driver,drive,task,known)
        setup=base.read(vehicle.out/"SETUP.json")
        measured=vehicle.scan()
        assert measured["native_tick"]==0 and np.allclose(measured["xy"],task["start_xy"],rtol=0,atol=1e-8)
        initial_pose=vehicle.body()
        assert abs(initial_pose[2]-task["start_yaw"])<=1e-8
        assert vehicle.count==0 and vehicle.bad==0 and vehicle.min_clear>=.15
        initial_clearance=vehicle.min_clear
        actor=setup["actor"]
        actual=vehicle.d.mocap_pos[actor["mocap_id"],:2]
        expected=np.asarray(actor["anchor_xy"])+np.asarray(actor["axis_xy"])*actor["amplitude_m"]*np.sin(task["phase"])
        assert np.max(abs(actual-expected))<=1e-8
        for gid,_,row in changes:
            assert np.array_equal(vehicle.m.geom_pos[gid,:2],row[:2])
            assert np.array_equal(vehicle.m.geom_size[gid,:2],row[2:])

        from sensor_model import corrupt
        from phase14_sensor_utils import get_lidar_features
        sensor=SimpleNamespace(robot_xy=np.asarray(measured["xy"],np.float32),robot_yaw=measured["yaw"],
            map_min=-5.,map_max=5.,rect_obstacles=np.asarray(known["known_rectangles"],np.float32),
            circle_obstacles=np.asarray([*known["known_circles"],[*actual,actor["radius_m"]]],np.float32))
        raw=get_lidar_features(sensor,num_rays=32,max_range=3.)
        noise=corrupt(raw,setup["seed"],setup["noise"]["lidar_call"],"lidar",3.)*3
        assert np.array_equal(noise,measured["ranges"]) and np.array_equal(raw,measured["raw_lidar"])

        keys=("known","limits","slew_per_second","actuator_ids","dt")
        public={name:setup[name] for name in keys}
        gate=HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
        model=fixed.ProductionGate(public)
        shape=(2301,1,2)
        strip={"lo":np.broadcast_to([-5.,.8],shape),"hi":np.broadcast_to([5.,1.5],shape),"tracked_at_s":0.}
        stop,*_=steering.evaluate(model,fixed.live_origin(vehicle,0.),(0.,0.),gate,geometry,strip)
        assert stop["stop_native"]==2200 and stop["admitted"]
        for i in range(2200):
            if i and i%5==0:
                vehicle.scan()
            vehicle.step(0.,0.,False)
        vehicle.scan()
        stats=vehicle.finish()
        assert stats["actual_native"]==stats["fully_recorded_native"]==stats["root_guard_native_count"]==2200
        assert stats["bad_contacts"]==0
        from qualify_capability import replay_capability
        replay=replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"]==2200
        method="VERTICAL-PUBLIC-STRIP-STOP"
        driver.pilot.write(drive/"REPLAY.json",replay)
        driver.pilot.write(drive/"SOURCE_MANIFEST.json",{"remote_source_barrier":True})
        driver.pilot.write(drive/"CAPABILITY_SUMMARY.json",{"method":method,"normal_native":0,
            "stop_native":2200,"actual_native":stats["actual_native"],"recorded_native":stats["fully_recorded_native"],
            "bad_contacts":0,"minimum_clearance_m":stats["minimum_actual_clearance_m"],
            "live_sensor_packets":len(vehicle.sensor_rows),"solver_calls":0})
        subprocess.run([sys.executable,"-B",str(driver.OLD/"independent_audit.py"),str(drive),method],check=True)
        subprocess.run([sys.executable,"-B",str(HERE/"audit_stop.py"),str(drive)],check=True)
        driver.pilot.write(drive/"RESULT.json",{
            "passed":stop["admitted"],"condition":key,"initial_actual_clearance_m":initial_clearance,
            "minimum_actual_clearance_m":stats["minimum_actual_clearance_m"],
            "rotated_measured_history_envelope_difference_m":equivariance,"static_geometry_count":len(changes),
            "initial_noisy_packet_independently_reconstructed":True,"model_sha256":setup["model_sha256"],
            "actual_mocap_error_m":float(np.max(abs(actual-expected))),"full_stop":stop,
            "new_physical_steps":2200,"new_formal_outcomes":0})


if __name__=="__main__":
    main()
