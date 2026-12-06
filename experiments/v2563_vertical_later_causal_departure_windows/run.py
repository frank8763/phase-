"""Apply the same causal window screen at two new physical checkpoints."""
import gzip
import hashlib
import json
import math
import os

import numpy as np

from dispatch import CHECKPOINTS,EXP,FLOOR,OBSERVATION,ORACLE,OUT,PATH,PHASES,ROOT,STOP,WAIT_SECONDS,load

original = load(EXP/"v2561_vertical_causal_departure_windows/run.py","vertical_frozen_departure_screen")


def evaluate(base,dense,key,path,oracle,axis,periodic,policy,position):
    folder = OBSERVATION/key/"drive/vehicle"
    setup = base.read(folder/"SETUP.json")
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets = json.load(stream)
    end = packets[-1]["native_tick"]
    assert [p["native_tick"] for p in packets]==list(range(0,end+1,5))
    public = {name:setup[name] for name in ("known","actuator_ids","limits","slew_per_second","dt")}
    assert setup["known"]==base.read(PATH/"vehicle/SETUP.json")["known"] and setup["dt"]==original.DT
    actor = axis.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
    field = policy.Gate(public).footprint
    path_static = policy.pose_values(field,path)-original.GEOMETRY_PADDING
    ages = np.arange(WAIT_SECONDS*original.TICKS_PER_SECOND+len(path))*original.DT
    history,measurements = [],[]
    first_track,fault = None,None
    for packet in packets:
        tick = packet["native_tick"]
        if fault is None:
            try:
                actor.observe({k:packet[k] for k in ("native_tick","time","xy","yaw","ranges")})
                estimate = actor.axis_gate.estimate
                if estimate is not None:
                    if first_track is None:
                        first_track = tick
                    if tick%50==0:
                        cells = np.asarray(estimate["outer_state_cells"])
                        history.append((packet["time"],cells[:,0,1].min(),cells[:,1,1].max()))
            except (AssertionError,RuntimeError,ValueError) as error:
                fault = {"native":tick,"reason":f"{type(error).__name__}: {error}"}
        if tick not in CHECKPOINTS:
            continue
        stationary = np.asarray([*packet["xy"],packet["yaw"]])
        stationary_static = float(policy.pose_values(field,stationary[None])[0]-original.GEOMETRY_PADDING)
        tracked = actor if fault is None else axis.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
        arms = original.hull(tracked,history,packet["time"],ages,periodic,policy.union_belief)
        scored = {label:original.score(box,path,stationary,field,policy.motion_tracker.paired_rectangle_clearance,
                                       (path_static,stationary_static)) for label,box in arms.items()}
        for label,boxes in arms.items():
            original.audit(scored[label],boxes,key,tick,packet["time"],ages,path,oracle,setup["actor"],position)
        measurements.append({
            "native":tick,"packets_available":tick//5+1,"history_frames":len(history),
            "first_track_native":first_track,"tracking_fault":fault,
            "start_pose_delta_m":math.dist(stationary[:2],path[0,:2]),
            "start_yaw_delta_rad":abs(math.remainder(stationary[2]-path[0,2],math.tau)),
            "methods":scored,
        })
        print(f"{key} native={tick} causal history={len(history)}",flush=True)
    for tick in CHECKPOINTS:
        if tick>end:
            measurements.append({"native":tick,"classification":"unexecuted","reason":"physical_observation_stopped_earlier"})
    assert [r["native"] for r in measurements]==list(CHECKPOINTS)
    return measurements


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    dense = load(EXP/"v2390_dense_causal_prospective/run.py")
    axis = load(EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py")
    periodic = load(EXP/"v2361_crossing_periodic_constraint_tube/tube.py")
    exact = load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    import policy

    with base.locks():
        for file,digest in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/file).read_bytes()).hexdigest()==digest,file
        path = original.read_path()
        oracle = {row["delay_s"]:row for row in base.read(ORACLE)["all_delays"]}
        states = base.read(OBSERVATION/"SUMMARY/drive/RESULT.json")["conditions"]
        values = {}
        for key in PHASES:
            if states[key]["classification"] in ("technical_censor","unexecuted"):
                values[key] = [{"native":tick,"classification":"unexecuted","reason":"no_complete_parent_audit"} for tick in CHECKPOINTS]
            else:
                values[key] = evaluate(base,dense,key,path,oracle,axis,periodic,policy,exact.actor_at)
        (OUT/"drive").mkdir()
        result = {"passed":True,"conditions":values,"recorded_motion_native":len(path)-1-STOP,
                  "recorded_stop_native":STOP,"threshold_m":FLOOR,"timing_and_geometry_padding_m":original.PADDING,
                  "new_physical_steps":0,"new_formal_outcomes":0}
        (OUT/"drive/RESULT.json").write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")


if __name__=="__main__":
    main()
