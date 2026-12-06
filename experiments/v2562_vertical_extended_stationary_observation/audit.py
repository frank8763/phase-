"""Reconstruct full stationary authority and causal observations separately."""
import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np

from dispatch import EXP,HERE,PRIOR,load

runner = load(HERE/"run.py","extended_stationary_audited_runner")
sensor = load(EXP/"v2551_vertical_common_full_stop_departure/audit.py","stationary_extended_sensor_audit")
reference,steer = runner.reference,runner.steer


def read(path):
    return json.loads(path.read_text())


def main(drive,key):
    modules = reference.modules()
    driver,dense,_,_ = modules
    saved = load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    anchor = PRIOR/key/"REFERENCE/drive"
    folder = drive/"vehicle"
    setup,commands = (read(folder/name) for name in ("SETUP.json","BODY_COMMANDS.json"))
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets = json.load(stream)
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as data, np.load(
        folder/"INITIAL_STATE.npz",allow_pickle=False,
    ) as zero:
        trace,state = dict(data),zero["state"]
    q,v = trace["qpos"],trace["qvel"]
    native = len(q)
    assert len(commands)==native
    assert all(row[1:3]==[0.,0.] and not row[5] for row in commands)
    assert [p["native_tick"] for p in packets]==list(range(0,native+1,5))
    assert trace["clearance"].min()>=.15-1e-8 and trace["self_margin"].min()>=-1e-10
    for boundary in range(steer.STOP,native+1,steer.STOP):
        tail = v[boundary-50:boundary]
        assert np.linalg.norm(tail[:,:2],axis=1).max()<=.03 and abs(tail[:,5]).max()<=.03
    sensor.check_sensor_prefix(packets,setup["actor"],setup,trace,state,exact)
    centers = trace["mocap_pos"][:,setup["actor"]["mocap_id"],:2]
    assert np.all((-5<=centers[:,0])&(centers[:,0]<=5)&(.8<=centers[:,1])&(centers[:,1]<=1.5))
    vehicle = saved.SavedVehicle(trace,state,packets,commands,setup)
    vehicle.adapter = exact.exact_adapter(dense.ref,setup)
    yaw = np.arctan2(2*(q[:,3]*q[:,6]+q[:,4]*q[:,5]),1-2*(q[:,5]**2+q[:,6]**2))
    cursor, minimum_reserve = 0, float("inf")

    def authority(begin,end,poses,proof):
        nonlocal cursor,minimum_reserve
        assert begin==cursor and end-begin==steer.STOP
        expected = poses[1:steer.STOP+1]
        delta = expected[:,2]-yaw[begin:end]
        drift = np.linalg.norm(q[begin:end,:2]-expected[:,:2],axis=1)+(
            math.hypot(.44,.375)*abs(np.arctan2(np.sin(delta),np.cos(delta))))
        floor = min(proof[name] for name in ("static_motion_m","static_stop_m","actor_motion_m","actor_stop_m"))
        reserve = floor-.15-float(drift.max())
        assert reserve>=0,(begin,end,reserve)
        minimum_reserve = min(minimum_reserve,reserve)
        cursor = end

    def prefix(actual):
        old = anchor/"vehicle"
        with np.load(old/"NATIVE_TRACE.npz",allow_pickle=False) as data:
            assert actual.count==len(data["time"])==steer.STOP
            assert all(np.array_equal(trace[name][:actual.count],data[name]) for name in data.files)
        with gzip.open(old/"SENSORS.json.gz","rt") as stream:
            assert actual.sensor_rows==json.load(stream)
        with gzip.open(old/"CONTACTS.json.gz","rt") as original, gzip.open(folder/"CONTACTS.json.gz","rt") as current:
            assert json.load(current)[:actual.count+1]==json.load(original)

    journal = drive/"RECONSTRUCTED_STATIONARY_CERTIFICATES.jsonl"
    reason = runner.execute(vehicle,setup,modules,read(anchor/"RESULT.json"),journal,prefix,authority)
    assert vehicle.count==cursor==native and journal.read_bytes()==(drive/"STATIONARY_CERTIFICATES.jsonl").read_bytes()
    driver.pilot.write(drive/"TRAJECTORY_AUDIT.json",{
        "passed":True,"verified_stationary_native":native,"verified_sensor_packets":len(packets),
        "complete_brakes":native//steer.STOP,"minimum_physical_reserve_m":minimum_reserve,
        "actuator_reconstruction_error":vehicle.maximum_ctrl_error,"termination":reason,
        "exact_original_stationary_prefix":True,
    })

    tracked = reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],setup)
    history_frames = 0
    first_track = None
    fault = None
    checkpoints = {}
    for packet in packets:
        tick = packet["native_tick"]
        if fault is None:
            try:
                tracked.observe({name:packet[name] for name in ("native_tick","time","xy","yaw","ranges")})
                if tracked.axis_gate.estimate is not None:
                    if first_track is None:
                        first_track = tick
                    if tick%50==0:
                        history_frames += 1
            except (AssertionError,RuntimeError,ValueError) as error:
                fault = {"native":tick,"error":f"{type(error).__name__}: {error}"}
        if tick and tick%steer.STOP==0:
            checkpoints[str(tick)] = history_frames
    driver.pilot.write(drive/"OBSERVATION_AUDIT.json",{
        "passed":True,"first_track_native":first_track,"track_fault":fault,
        "checkpoints":checkpoints,"stationary_only":True,
    })


if __name__=="__main__":
    main(Path(sys.argv[1]),sys.argv[2])
