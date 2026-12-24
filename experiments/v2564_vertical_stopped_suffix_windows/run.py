"""Screen a real archived route suffix from the observed stopped approach."""
import gzip
import hashlib
import json
import math
import os

import numpy as np

from dispatch import EXP,FLOOR,LATER,OBSERVATION,OUT,PATH,PHASES,ROOT,STOP,WAIT_SECONDS,load

shared = load(EXP/"v2561_vertical_causal_departure_windows/run.py","frozen_vertical_departure_geometry")


def phase_history(actor,packets):
    samples = []
    first = None
    fault = None
    for packet in packets:
        tick = packet["native_tick"]
        try:
            actor.observe({key:packet[key] for key in ("native_tick","time","xy","yaw","ranges")})
            state = actor.axis_gate.estimate
            if state is None:
                continue
            if first is None:
                first = tick
            if tick%50==0:
                cells = np.asarray(state["outer_state_cells"])
                samples.append((packet["time"],cells[:,0,1].min(),cells[:,1,1].max()))
        except (AssertionError,RuntimeError,ValueError) as error:
            fault = {"native":tick,"reason":f"{type(error).__name__}: {error}"}
            break
    return first,samples,fault


def evaluate(base,dense,drive,path,reference_velocity,axis,periodic,policy,position):
    folder = drive/"vehicle"
    setup = base.read(folder/"SETUP.json")
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets = json.load(stream)
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as actual:
        native = len(actual["time"])
        stationary = shared.poses(actual["qpos"][-1:])[0]
        speed = float(np.linalg.norm(actual["qvel"][-1,:2]))
        assert actual["time"][-1]==packets[-1]["time"]
        assert np.linalg.norm(actual["qvel"][-50:,:2],axis=1).max()<=.03
    assert [p["native_tick"] for p in packets]==list(range(0,native+1,5))
    assert np.array_equal(stationary[:2],packets[-1]["xy"])
    normal = len(path)-1-STOP
    index = int(np.argmin(np.linalg.norm(path[1:normal+1,:2]-stationary[:2],axis=1)))+1
    suffix = path[index:]
    assert len(suffix)>STOP
    public = {name:setup[name] for name in ("known","actuator_ids","limits","slew_per_second","dt")}
    assert setup["known"]==base.read(PATH/"vehicle/SETUP.json")["known"] and setup["dt"]==shared.DT
    marker = packets[-1]
    clock = marker["time"]
    actor = axis.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
    first,history,fault = phase_history(actor,packets)
    live = actor if fault is None else axis.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
    field = policy.Gate(public).footprint
    geometry = policy.motion_tracker.paired_rectangle_clearance
    static = (policy.pose_values(field,suffix)-shared.GEOMETRY_PADDING,
              float(policy.pose_values(field,stationary[None])[0]-shared.GEOMETRY_PADDING))
    ages = np.arange(WAIT_SECONDS*shared.TICKS_PER_SECOND+len(suffix))*shared.DT
    arms = shared.hull(live,history,clock,ages,periodic,policy.union_belief)
    scored = {label:shared.score(box,suffix,stationary,field,geometry,static) for label,box in arms.items()}

    # The evaluator is computed after all causal selections and uses the same pose sequence.
    truth = position(setup["actor"],clock+ages)
    oracle = shared.score((truth,truth),suffix,stationary,field,geometry,static)
    for label,boxes in arms.items():
        shared.audit(scored[label],boxes,"unused",native,clock,ages,suffix,{},setup["actor"],position)
        if boxes is not None:
            for row,true_row in zip(scored[label]["trials"],oracle["trials"],strict=True):
                assert row["relative_wait_s"]==true_row["relative_wait_s"]
                row["matched_oracle_lower_m"] = true_row["lower_m"]
    return {
        "actual_stopped_native":native,"actual_pose":stationary.tolist(),"measured_translation_m_s":speed,
        "nearest_reference_native":index,"matched_reference_pose":suffix[0].tolist(),
        "matched_reference_translation_m_s":float(np.linalg.norm(reference_velocity[index-1,:2])),
        "start_pose_delta_m":math.dist(stationary[:2],suffix[0,:2]),
        "start_yaw_delta_rad":abs(math.remainder(stationary[2]-suffix[0,2],math.tau)),
        "suffix_moving_native":len(suffix)-1-STOP,"suffix_stop_native":STOP,
        "causal_first_track_native":first,"causal_history_frames":len(history),"tracking_fault":fault,
        "methods":scored,"oracle_after_scoring":oracle,
    }


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    dense=load(EXP/"v2390_dense_causal_prospective/run.py")
    axis=load(EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py")
    periodic=load(EXP/"v2361_crossing_periodic_constraint_tube/tube.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    import policy
    with base.locks():
        for path,digest in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
        path = shared.read_path()
        with np.load(PATH/"vehicle/NATIVE_TRACE.npz",allow_pickle=False) as source:
            velocity = source["qvel"]
        values = {}
        for scope in (OBSERVATION,LATER):
            values[scope.name] = {}
            for key in PHASES:
                record = evaluate(base,dense,scope/key/"drive",path,velocity,axis,periodic,policy,exact.actor_at)
                values[scope.name][key] = record
                print(f"{scope.name} {key}: {record['suffix_moving_native']} measured reference steps plus stop",flush=True)
        (OUT/"drive").mkdir()
        result = {"passed":True,"conditions":values,"threshold_m":FLOOR,
                  "new_physical_steps":0,"new_formal_outcomes":0}
        (OUT/"drive/RESULT.json").write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")


if __name__=="__main__":
    main()
