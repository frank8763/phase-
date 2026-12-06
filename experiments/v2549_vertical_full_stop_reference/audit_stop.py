"""Verify the stationary physical record, actor and every produced sensor packet."""
import gzip
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP,ROOT


def main(folder):
    sys.path[:0]=[str(EXP/"v733_early_low_translation_scan"),
                 str(ROOT/"runtime/mk-mini/training/phase14_lidar_depth_nav/envs")]
    from phase14_sensor_utils import get_lidar_features
    from sensor_model import corrupt

    vehicle=folder/"vehicle"
    setup=json.loads((vehicle/"SETUP.json").read_bytes())
    commands=json.loads((vehicle/"BODY_COMMANDS.json").read_bytes())
    with gzip.open(vehicle/"SENSORS.json.gz","rt") as stream:
        scans=json.load(stream)
    with np.load(vehicle/"NATIVE_TRACE.npz",allow_pickle=False) as data,np.load(
        vehicle/"INITIAL_STATE.npz",allow_pickle=False,
    ) as initial:
        trace=dict(data)
        first=initial["state"]
    actor=setup["actor"]
    assert len(commands)==len(trace["time"])==2200
    assert all(command[1:3]==[0.,0.] and not command[5] for command in commands)
    assert [p["native_tick"] for p in scans]==list(range(0,2201,5))
    assert float(trace["clearance"].min())>=.15-1e-8 and float(trace["self_margin"].min())>=-1e-10
    last=trace["qvel"][-50:]
    assert np.linalg.norm(last[:,:2],axis=1).max()<=.03 and abs(last[:,5]).max()<=.03
    times=np.r_[0.,trace["time"]]
    centers=np.asarray(actor["anchor_xy"])+(actor["amplitude_m"]*np.sin(
        actor["omega_rad_s"]*times+actor["phase_rad"]))[:,None]*np.asarray(actor["axis_xy"])
    measured=trace["mocap_pos"][:,actor["mocap_id"],:2]
    error=float(np.max(abs(centers[1:]-measured)))
    assert error<=1e-8
    assert np.all((centers[:,1]>=.8)&(centers[:,1]<=1.5))
    qpos=np.vstack((first[1:1+trace["qpos"].shape[1]],trace["qpos"]))
    known=setup["known"]
    for packet in scans:
        tick=packet["native_tick"]
        q=qpos[tick]
        yaw=math.atan2(2*(q[3]*q[6]+q[4]*q[5]),1-2*(q[5]**2+q[6]**2))
        assert packet["time"]==times[tick] and np.array_equal(packet["xy"],q[:2])
        assert packet["yaw"]==float(np.float32(yaw))
        sensor=SimpleNamespace(robot_xy=np.asarray(q[:2],np.float32),robot_yaw=packet["yaw"],
            map_min=-5.,map_max=5.,rect_obstacles=np.asarray(known["known_rectangles"],np.float32),
            circle_obstacles=np.asarray([*known["known_circles"],[*centers[tick],actor["radius_m"]]],np.float32))
        raw=get_lidar_features(sensor,num_rays=32,max_range=3.)
        noise=corrupt(raw,setup["seed"],setup["noise"]["lidar_call"]+tick//5,"lidar",3.)*3
        assert np.array_equal(raw,packet["raw_lidar"]) and np.array_equal(noise,packet["ranges"]),tick
    (folder/"TRAJECTORY_AUDIT.json").write_text(json.dumps({
        "passed":True,"verified_stationary_native":2200,"verified_sensor_packets":len(scans),
        "actor_motion_max_mocap_error_m":error,"public_strip_every_native_covers_actor":True,
    },indent=2)+"\n")


if __name__=="__main__":
    main(Path(sys.argv[1]))
