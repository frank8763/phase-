"""Compare two causal tubes and four fixed requests at each measured refusal."""
import gzip
import hashlib
import json
import os
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, OUT, PHASES, RECOVERY, ROOT, STATIC, audited, data_for, load

steer = load(EXP/"v2531_heldout_dynamic_steering_gate/steering_certificate.py")
axis = load(EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py")
periodic = load(EXP/"v2361_crossing_periodic_constraint_tube/tube.py")
SPEEDS = (.065,.05)


def intersect_axis(forecast, interval):
    if interval is None:
        return None
    low,high = forecast["lo"].copy(),forecast["hi"].copy()
    low[:,:,0] = np.maximum(low[:,:,0],interval[0][:,None])
    high[:,:,0] = np.minimum(high[:,:,0],interval[1][:,None])
    keep = (low<=high).all(axis=2)
    if not keep.any(axis=1).all():
        return None
    tick,first = np.arange(len(keep)),keep.argmax(axis=1)
    return {**forecast,"lo":np.where(keep[:,:,None],low,low[tick,first][:,None,:]),
            "hi":np.where(keep[:,:,None],high,high[tick,first][:,None,:])}


def gap(forecast,truth):
    lower,upper = forecast["lo"],forecast["hi"]
    return float(max(0.,np.maximum(lower-truth[:,None],truth[:,None]-upper).max(axis=2).min(axis=1).max()))


def first_moving_refusal(journal):
    previous = None
    for row in journal:
        if "motion" not in row:
            continue
        if not row["motion"]["admitted"] and previous is not None and row["cycle"] == previous["cycle"]:
            assert previous["motion"]["admitted"] and previous["tick"]+steer.PREFIX == row["tick"]
            return row,previous
        previous = row
    return None


def measure(base,dense,fixed,geometry,saved,exact,key,state):
    if not audited(state):
        return {"classification":"unexecuted","reason":"upstream_cell_without_complete_audit"}
    source = data_for(key)
    journal = [json.loads(line) for line in (source/"RESTART_CERTIFICATES.jsonl").read_text().splitlines()]
    event = first_moving_refusal(journal)
    if event is None:
        return {"classification":"unexecuted","reason":"no_post_restart_moving_refusal"}
    refused,previous = event
    folder = source/"vehicle"
    setup,commands = (base.read(folder/name) for name in ("SETUP.json","BODY_COMMANDS.json"))
    end = refused["tick"]
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets = json.load(stream)[:end//steer.PREFIX+1]
    assert [p["native_tick"] for p in packets] == list(range(0,end+1,steer.PREFIX))
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as data, np.load(
        folder/"INITIAL_STATE.npz",allow_pickle=False,
    ) as initial:
        trace = {k:data[k] for k in ("qpos","qvel","ctrl")}
        state = initial["state"]
    public = {k:setup[k] for k in ("known","actuator_ids","limits","slew_per_second","dt")}
    actor = axis.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
    vehicle = saved.SavedVehicle(trace,state,packets,commands,public)
    vehicle.adapter = exact.exact_adapter(dense.ref,public)
    for command in commands[:end]:
        vehicle.step(command[1],command[2],command[5])

    history = []
    for packet in packets:
        actor.observe({k:packet[k] for k in ("native_tick","time","xy","yaw","ranges")})
        estimate = actor.axis_gate.estimate
        if estimate is not None and packet["native_tick"] % 50 == 0:
            cells = np.asarray(estimate["outer_state_cells"])
            history.append((packet["time"],cells[:,0,1].min(),cells[:,1,1].max()))
    now = packets[-1]["time"]
    times = now+np.arange(steer.FORECAST+1)*setup["dt"]
    history = [row for row in history if row[0]>=now-40.]
    forecast = actor.bundle()
    assert forecast is not None
    constrained = intersect_axis(forecast,periodic.bounds(history,times))
    root = fixed.live_origin(vehicle,now)
    model = fixed.ProductionGate(public)
    baseline = refused["motion"]["request"]
    curvature = baseline[1]/baseline[0]
    bank = [("refused",baseline),("previously_admitted",previous["motion"]["request"])]
    bank.extend((f"speed_{speed:.3f}",(speed,speed*curvature)) for speed in SPEEDS)
    rows = {}
    for label,command in bank:
        rows[label] = {}
        for tag,outer in (("original",forecast),("periodic_history",constrained)):
            if outer is None:
                continue
            proof,*_ = steer.evaluate(model,root,command,actor,geometry,outer)
            rows[label][tag] = proof
    assert rows["refused"]["original"] == refused["motion"]
    for row in rows.values():
        if "periodic_history" in row:
            assert row["original"]["trace_sha256"] == row["periodic_history"]["trace_sha256"]
    truth = exact.actor_at(setup["actor"],times)
    gaps = {"original":gap(forecast,truth),
            "periodic_history":None if constrained is None else gap(constrained,truth)}
    qualified = {name:{tag:proof["admitted"] and gaps[tag]<=1e-7 for tag,proof in row.items()}
                 for name,row in rows.items()}
    return {"classification":"measured_saved_root","native":end,"history_frames":len(history),
            "realized_prefix_ctrl_error":vehicle.maximum_ctrl_error,
            "coverage_gap_m":gaps,"proofs":rows,"qualified":qualified}


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    dense = load(EXP/"v2390_dense_causal_prospective/run.py")
    fixed = load(EXP/"v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT = STATIC
    guard = load(EXP/"v2305_crossing_brake/screen.py")
    from policy import motion_tracker
    geometry = SimpleNamespace(GEOMETRY=guard,motion_tracker=motion_tracker)
    saved = load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    with base.locks():
        for path,expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest() == expected,path
        states = base.read(RECOVERY/"SUMMARY/drive/RESULT.json")["conditions"]
        rows = {key:measure(base,dense,fixed,geometry,saved,exact,key,states[key]) for key in PHASES}
        (OUT/"drive").mkdir()
        with (OUT/"drive/RESULT.json").open("x") as stream:
            json.dump({"passed":True,"conditions":rows,"new_physical_steps":0,"new_formal_outcomes":0},
                      stream,indent=2,allow_nan=False)
            stream.write("\n")


if __name__ == "__main__":
    main()
