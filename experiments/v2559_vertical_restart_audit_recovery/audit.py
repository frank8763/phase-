"""Independently reconstruct causal authority on the complete physical trace."""
import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np

from dispatch import EXP, PRIOR, REFERENCE, load

producer = load(EXP/"v2557_vertical_receding_restart/run.py", "vertical_restart_producer_for_audit")
execute, reference, steer = producer.execute, producer.reference, producer.steer

sensor_audit = load(EXP/"v2551_vertical_common_full_stop_departure/audit.py", "vertical_sensor_audit")


def check(scope,key,destination):
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    exact = load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    saved = load(EXP/"v2352_online_entry_trace_validation/screen.py")
    modules = reference.modules()
    driver,dense,_,_ = modules
    task = base.read(PRIOR/key/"TASK.json")
    folder = scope/"vehicle"
    setup,commands = (base.read(folder/name) for name in ("SETUP.json","BODY_COMMANDS.json"))
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets = json.load(stream)
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as data, np.load(
        folder/"INITIAL_STATE.npz",allow_pickle=False,
    ) as initial:
        trace = dict(data)
        state = initial["state"]
    q,v,clock = (trace[k] for k in ("qpos","qvel","time"))
    assert len(commands) == len(q)
    assert [p["native_tick"] for p in packets] == list(range(0,len(q)+1,5))
    assert trace["clearance"].min() >= .15-1e-8 and trace["self_margin"].min() >= -1e-10
    assert np.linalg.norm(v[-50:,:2],axis=1).max() <= .03 and abs(v[-50:,5]).max() <= .03
    sensor_audit.check_sensor_prefix(packets,setup["actor"],setup,trace,state,exact)
    vehicle = saved.SavedVehicle(trace,state,packets,commands,setup)
    vehicle.adapter = exact.exact_adapter(dense.ref,setup)
    yaw = np.arctan2(2*(q[:,3]*q[:,6]+q[:,4]*q[:,5]),1-2*(q[:,5]**2+q[:,6]**2))
    last = spans = 0
    max_gap, min_reserve = 0., float("inf")

    def authority(begin,end,certificate):
        nonlocal last,spans,max_gap,min_reserve
        origin,poses,tube,minimum = certificate
        assert begin == last and origin <= begin < end <= origin+len(poses)-1
        lo,hi = (tube[name] for name in ("lo","hi"))
        stamp = float(clock[origin-1]) if origin else float(state[0])
        truth = exact.actor_at(setup["actor"],stamp+setup["dt"]*np.arange(len(lo)))
        gap = float(np.maximum(lo-truth[:,None],truth[:,None]-hi).max(axis=2).min(axis=1).max())
        predicted = poses[begin-origin+1:end-origin+1]
        delta_yaw = predicted[:,2]-yaw[begin:end]
        errors = np.linalg.norm(q[begin:end,:2]-predicted[:,:2],axis=1)+(
            math.hypot(.44,.375)*abs(np.arctan2(np.sin(delta_yaw),np.cos(delta_yaw))))
        reserve = minimum-.15-float(errors.max())
        assert gap <= 1e-7 and reserve >= 0,(begin,end,gap,reserve)
        last = end
        spans += 1
        max_gap = max(max_gap,gap)
        min_reserve = min(min_reserve,reserve)

    def prefix(actual):
        old = REFERENCE/key/"drive/vehicle"
        with np.load(old/"NATIVE_TRACE.npz",allow_pickle=False) as data:
            assert actual.count == len(data["time"])
            assert all(np.array_equal(trace[name][:actual.count],data[name]) for name in data.files)
        with gzip.open(old/"SENSORS.json.gz","rt") as stream:
            assert actual.sensor_rows == json.load(stream)
        with gzip.open(old/"CONTACTS.json.gz","rt") as original, gzip.open(folder/"CONTACTS.json.gz","rt") as current:
            assert json.load(current)[:actual.count+1] == json.load(original)

    reconstructed = destination/"RECONSTRUCTED"
    reconstructed.mkdir()
    result = execute(vehicle,setup,task,modules,base,key,reconstructed,prefix,authority)
    for name in ("MATCHED_PREFIX.jsonl","RESTART_CERTIFICATES.jsonl"):
        assert (reconstructed/name).read_bytes() == (scope/name).read_bytes()
    assert last == vehicle.count == len(q) == result["actual_native"]
    assert all(row[1:3] == [0.,0.] and not row[5] for row in commands[-steer.STOP:])
    driver.pilot.write(destination/"CAUSAL_AUDIT.json",{
        "passed":True,"physical_steps":last,"authority_spans":spans,
        "minimum_physical_reserve_m":min_reserve,"maximum_actor_coverage_gap_m":max_gap,
        "verified_sensor_packets":len(packets),"actuator_reconstruction_error":vehicle.maximum_ctrl_error,
        "original_full_stop_prefix_exact":True,"independent_process":True,
    })
    driver.pilot.write(destination/"TRAJECTORY_AUDIT.json",{
        "passed":True,"full_stop_native":steer.STOP,"physical_steps":last,"status":result["status"],
    })


    return driver,result,trace


def recover(scope,key,destination):
    driver,result,trace = check(scope,key,destination)
    prior = json.loads((scope/"CAPABILITY_SUMMARY.json").read_text())
    replay = json.loads((scope/"REPLAY.json").read_text())
    assert replay["passed"] and replay["replay_native"] == result["actual_native"] == prior["actual_native"]
    task = json.loads((PRIOR/key/"TASK.json").read_text())
    q = trace["qpos"][-1]
    distance = float(np.linalg.norm(q[:2]-task["goal_xy"]))
    heading = abs(math.remainder(sensor_audit.yaw_for(q)-task["goal_yaw"],math.tau))
    speed = float(np.linalg.norm(trace["qvel"][-1,:2]))
    arrived = distance <= .45 and heading <= .15 and speed <= .03
    outcome = ("technical_censor" if result["fault"] else "strict_arrival" if arrived else
               "safety_refusal" if result["status"] in {"STOPPED_ROOT_REFUSED","CAUSAL_TRACK_UNAVAILABLE","DEPARTURE_CAP"}
               else "other_nonarrival")
    driver.pilot.write(destination/"RESULT.json",{
        **result,"passed":True,"supplementary_classification":outcome,
        "original_classification":"technical_censor","new_physical_steps":0,
        "physical_steps":prior["actual_native"],"stop_native":steer.STOP,
        "terminal_distance_m":distance,"heading_error_rad":heading,
        "minimum_clearance_m":prior["minimum_clearance_m"],"bad_contacts":prior["bad_contacts"],
        "replay_error":replay["maximum_qpos_qvel_ctrl_mocap_error"],
    })


if __name__ == "__main__":
    scope = Path(sys.argv[1])
    check(scope,sys.argv[2],scope)
