"""Qualify the newly registered horizontal moving actor at the actual root."""
import hashlib
import os
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, HERE, OUT, ROOT, load


def main():
    key,stage=sys.argv[1:]
    key=key.replace("-","_")
    assert stage=="measure" and os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    driver=load(EXP/"v2330_static_terminal_alignment/paired_drive.py")
    dense=load(EXP/"v2390_dense_causal_prospective/run.py")
    fixed=load(EXP/"v2326_global_static_bound_allocator/run_fixed.py")
    scene=load(HERE/"scene.py","phase_v2706_north_scene")
    steering=load(EXP/"v2531_heldout_dynamic_steering_gate/steering_certificate.py")
    guard=load(EXP/"v2305_crossing_brake/screen.py")
    from policy import motion_tracker
    axis=load(EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py")
    geometry=SimpleNamespace(GEOMETRY=guard,motion_tracker=motion_tracker)
    scope=OUT/key
    task,known=(base.read(scope/name) for name in ("TASK.json","PUBLIC_MAP.json"))
    drive=scope/"REFERENCE/drive"
    drive.mkdir(parents=True)
    with base.locks():
        assert all(driver.pilot.sha(ROOT/name)==sha for name,sha in base.read(OUT/"SOURCE_READBACK.json")["files"].items())
        vehicle,changes=scene.make_vehicle(driver,drive,task,known)
        setup=base.read(vehicle.out/"SETUP.json")
        measured=vehicle.scan()
        assert measured["native_tick"]==0 and np.allclose(measured["xy"],task["start_xy"],rtol=0,atol=1e-8)
        initial_pose=vehicle.body()
        assert abs(initial_pose[2]-task["start_yaw"])<=1e-8
        stats=vehicle.finish()
        assert stats["actual_native"]==stats["fully_recorded_native"]==stats["bad_contacts"]==0
        assert stats["minimum_actual_clearance_m"]>=.15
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
        gate=axis.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
        model=fixed.ProductionGate(public)
        shape=(2301,1,2)
        strip={"lo":np.broadcast_to([-5.,1.0],shape),"hi":np.broadcast_to([5.,1.64],shape),"tracked_at_s":0.}
        stop,*_=steering.evaluate(model,fixed.live_origin(vehicle,0.),(0.,0.),gate,geometry,strip)
        assert stop["stop_native"]==2200
        driver.pilot.write(drive/"RESULT.json",{
            "passed":stop["admitted"],"condition":key,"initial_actual_clearance_m":stats["minimum_actual_clearance_m"],
            "static_geometry_count":len(changes),
            "initial_noisy_packet_independently_reconstructed":True,"model_sha256":setup["model_sha256"],
            "actual_mocap_error_m":float(np.max(abs(actual-expected))),"full_stop":stop,
            "initial_scan_sha256":hashlib.sha256(base.record.transport.encoded(measured)).hexdigest(),
            "new_physical_steps":0,"new_formal_outcomes":0})


if __name__=="__main__":
    main()
