"""Independently reconstruct the north-route causal certificates."""
import gzip
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP,HERE,PRIOR,TRACE,load

reference=load(HERE/"run.py","phase_v2710_physical_reference")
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



def audit(output,key):
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    saved=load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    driver,dense,fixed,geometry=reference.modules()
    folder=output/"vehicle"
    task=base.read(PRIOR/key/"TASK.json")
    public_task={name:task[name] for name in ("goal_xy","goal_yaw","pose_stop_radius_m")}
    entry=base.read(PRIOR/key/"REFERENCE/drive/RESULT.json")
    setup,commands=(base.read(folder/name) for name in ("SETUP.json","BODY_COMMANDS.json"))
    actor=setup["actor"]
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets=json.load(stream)
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as data,np.load(
        folder/"INITIAL_STATE.npz",allow_pickle=False,
    ) as initial:
        trace=dict(data)
        state=initial["state"]
    q,velocity,clock=(trace[k] for k in ("qpos","qvel","time"))
    assert len(commands)==len(q)
    assert [p["native_tick"] for p in packets]==list(range(0,len(q)+1,5))
    assert float(trace["clearance"].min())>=.15-1e-8 and float(trace["self_margin"].min())>=-1e-10
    assert np.linalg.norm(velocity[-50:,:2],axis=1).max()<=.03 and abs(velocity[-50:,5]).max()<=.03
    check_sensor_prefix(packets,actor,setup,trace,state,exact)
    vehicle=saved.SavedVehicle(trace,state,packets,commands,setup)
    vehicle.adapter=exact.exact_adapter(dense.ref,setup)
    yaw=np.arctan2(2*(q[:,3]*q[:,6]+q[:,4]*q[:,5]),1-2*(q[:,5]**2+q[:,6]**2))
    last,spans,maximum_gap,minimum_reserve=0,0,0.,float("inf")

    def check_authority(begin,end,certificate):
        nonlocal last,spans,maximum_gap,minimum_reserve
        origin,poses,tube,minimum=certificate
        assert begin==last and origin<=begin<end<=origin+len(poses)-1
        lo,hi=(tube[key] for key in ("lo","hi"))
        time=float(clock[origin-1]) if origin else float(state[0])
        true=exact.actor_at(actor,time+.01*np.arange(len(lo)))
        gap=float(np.maximum(lo-true[:,None],true[:,None]-hi).max(axis=2).min(axis=1).max())
        expected=poses[begin-origin+1:end-origin+1]
        dyaw=expected[:,2]-yaw[begin:end]
        errors=np.linalg.norm(q[begin:end,:2]-expected[:,:2],axis=1)+(
            math.hypot(.44,.375)*abs(np.arctan2(np.sin(dyaw),np.cos(dyaw))))
        remaining=minimum-.15-float(errors.max())
        assert gap<=1e-7 and remaining>=0,(begin,end,gap,remaining)
        maximum_gap=max(maximum_gap,gap)
        minimum_reserve=min(minimum_reserve,remaining)
        last=end
        spans+=1

    def compare_prefix(_):
        anchor=TRACE[key]/"vehicle"
        with np.load(anchor/"NATIVE_TRACE.npz",allow_pickle=False) as original:
            for name in ("qpos","qvel","ctrl","mocap_pos","mocap_quat","time"):
                assert np.array_equal(trace[name][:2200],original[name]),name
        with gzip.open(anchor/"SENSORS.json.gz","rt") as stream:
            assert packets[:441]==json.load(stream)
        with gzip.open(anchor/"CONTACTS.json.gz","rt") as stream, gzip.open(folder/"CONTACTS.json.gz","rt") as actual:
            assert json.load(actual)[:reference.WAIT+1]==json.load(stream)

    reconstructed=output/"RECONSTRUCTED_CERTIFICATES.jsonl"
    normal,reason,fault=reference.execute(vehicle,setup,public_task,driver,dense,fixed,geometry,
        reconstructed,entry,check_authority,compare_prefix)
    compare_prefix(vehicle)
    assert reconstructed.read_bytes()==(output/"REFERENCE_CERTIFICATES.jsonl").read_bytes()
    assert last==len(q)==vehicle.count==normal+reference.STOP
    assert all(row[1:3]==[0.,0.] and not row[5] for row in commands[normal:])
    rows=[json.loads(line) for line in reconstructed.read_text().splitlines()]
    narrowed=next((r["tick"] for r in rows if r.get("outer")=="causal"),None)
    driver.pilot.write(output/"TRAJECTORY_AUDIT.json",{
        "passed":True,"termination":reason,"fault":fault,"verified_sensor_packets":len(packets),
        "covered_authority_spans":spans,"maximum_actor_coverage_gap_m":maximum_gap,
        "minimum_physical_reserve_m":minimum_reserve,"first_causal_move_native":narrowed,
        "actuator_max_error":vehicle.maximum_ctrl_error,"full_stop_native":reference.STOP,
    })


if __name__=="__main__":
    audit(Path(sys.argv[1]),sys.argv[2])
