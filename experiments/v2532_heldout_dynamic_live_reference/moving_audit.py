"""Independently reconstruct the physical reference and retained-stop authority."""
import gzip
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

from run import DEPARTURE, EXP, PRIOR, STOP, STATIONARY, execute, load, modules


def yaw_for(q):
    return math.atan2(2*(q[3]*q[6]+q[4]*q[5]),1-2*(q[5]**2+q[6]**2))


def check_sensor_prefix(packets, actor, setup, trace, state, exact):
    sys.path[:0] = [str(EXP/"v733_early_low_translation_scan"),
                    str(EXP.parent/"runtime/mk-mini/training/phase14_lidar_depth_nav/envs")]
    from phase14_sensor_utils import get_lidar_features
    from sensor_model import corrupt

    qpos, time = trace["qpos"],trace["time"]
    truth = exact.actor_at(actor,time)
    assert np.max(abs(truth-trace["mocap_pos"][:,actor["mocap_id"],:2])) <= 1e-8
    initial_pose = state[1:1+qpos.shape[1]]
    centers = np.vstack((exact.actor_at(actor,np.array([state[0]])),truth))
    known = setup["known"]
    rect = np.asarray(known["known_rectangles"],np.float32)
    for packet in packets:
        tick = packet["native_tick"]
        q = qpos[tick-1] if tick else initial_pose
        assert packet["time"] == (time[tick-1] if tick else state[0])
        assert np.array_equal(q[:2],packet["xy"]) and float(np.float32(yaw_for(q))) == packet["yaw"]
        sensor = SimpleNamespace(robot_xy=np.asarray(q[:2],np.float32), robot_yaw=packet["yaw"],
            map_min=-5.,map_max=5.,rect_obstacles=rect,
            circle_obstacles=np.asarray([*known["known_circles"],[*centers[tick],actor["radius_m"]]],np.float32))
        raw = get_lidar_features(sensor,num_rays=32,max_range=3.)
        ranges = corrupt(raw,setup["seed"],setup["noise"]["lidar_call"]+tick//5,"lidar",3.)*3
        assert np.array_equal(raw,packet["raw_lidar"]) and np.array_equal(ranges,packet["ranges"]),tick


def main(output,key):
    driver,dense,fixed,geometry = modules()
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    saved = load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    anchor = STATIONARY/key/"drive/vehicle"
    task = base.read(PRIOR/key/"TASK.json")
    directory = output/"vehicle"
    setup,commands = (base.read(directory/name) for name in ("SETUP.json","BODY_COMMANDS.json"))
    counts = base.read(output/"CAPABILITY_SUMMARY.json")
    with gzip.open(directory/"SENSORS.json.gz","rt") as stream:
        packets = json.load(stream)
    with np.load(directory/"NATIVE_TRACE.npz",allow_pickle=False) as native, np.load(
        directory/"INITIAL_STATE.npz",allow_pickle=False,
    ) as initial:
        trace = dict(native)
        state = initial["state"]
    q,velocity,clock = (trace[name] for name in ("qpos","qvel","time"))
    actor = setup["actor"]
    assert len(q) == len(commands) == counts["actual_native"]
    assert [p["native_tick"] for p in packets] == list(range(0,len(q)+1,5))
    assert float(trace["clearance"].min())>=.15-1e-8 and float(trace["self_margin"].min())>=-1e-10
    assert np.linalg.norm(velocity[-50:,:2],axis=1).max()<=.03 and abs(velocity[-50:,5]).max()<=.03
    yaw = np.arctan2(2*(q[:,3]*q[:,6]+q[:,4]*q[:,5]),1-2*(q[:,5]**2+q[:,6]**2))
    check_sensor_prefix(packets,actor,setup,trace,state,exact)
    vehicle = saved.SavedVehicle(trace,state,packets,commands,setup)
    vehicle.adapter = exact.exact_adapter(dense.ref,setup)
    covered, end_of_spans, maximum_gap, smallest_reserve = 0,0,0.,float("inf")

    def paired(_):
        with np.load(anchor/"NATIVE_TRACE.npz",allow_pickle=False) as archived:
            assert all(np.array_equal(trace[name][:DEPARTURE],archived[name][:DEPARTURE])
                       for name in ("qpos","qvel","ctrl","mocap_pos","mocap_quat","time"))
        with gzip.open(anchor/"SENSORS.json.gz","rt") as stream:
            reference = json.load(stream)
        assert packets[:DEPARTURE//5+1]==reference[:DEPARTURE//5+1]

    def audit(begin,end,cert):
        nonlocal covered,end_of_spans,maximum_gap,smallest_reserve
        start,poses,tube,clearance,_ = cert
        assert begin==end_of_spans and start<=begin<end<=start+len(poses)-1
        lo,hi = tube["lo"],tube["hi"]
        moment = clock[start-1] if start else state[0]
        true_center = exact.actor_at(actor,moment+.01*np.arange(len(lo)))
        gap = float(np.maximum(lo-true_center[:,None],true_center[:,None]-hi).max(axis=2).min(axis=1).max())
        maximum_gap = max(maximum_gap,gap)
        expected = poses[begin-start+1:end-start+1]
        angle = expected[:,2]-yaw[begin:end]
        deviation = np.linalg.norm(q[begin:end,:2]-expected[:,:2],axis=1)+(
            math.hypot(.44,.375)*abs(np.arctan2(np.sin(angle),np.cos(angle))))
        reserve = clearance-.15-float(deviation.max())
        smallest_reserve = min(smallest_reserve,reserve)
        assert reserve>=0. and gap<=1e-7,(begin,end,reserve,gap)
        covered += 1
        end_of_spans = end

    restored = output/"AUDIT_RECONSTRUCTED_CERTIFICATES.jsonl"
    normal,status,fault = execute(vehicle,setup,task,driver,dense,fixed,geometry,restored,audit,paired)
    assert restored.read_bytes()==(output/"MOVING_CERTIFICATES.jsonl").read_bytes()
    assert end_of_spans==vehicle.count==len(q)==normal+STOP
    assert counts["normal_native"]==normal and counts["stop_native"]==STOP
    assert all(row[1:3]==[0.,0.] and not row[5] for row in commands[normal:])
    driver.pilot.write(output/"TRAJECTORY_AUDIT.json",{
        "passed":True,"termination":status,"fault":fault,"physical_steps":len(q),"stop_steps":STOP,
        "verified_sensor_packets":len(packets),"covered_authority_spans":covered,
        "maximum_actor_coverage_gap_m":maximum_gap,"minimum_physical_clearance_reserve_m":smallest_reserve,
        "actuator_maximum_reconstruction_error":vehicle.maximum_ctrl_error,
    })


if __name__ == "__main__":
    main(Path(sys.argv[1]),sys.argv[2])
