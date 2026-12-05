"""Evaluate the two measured trajectories after the same late sensing move."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2427_a_late_measurement_comparison"
PARENT = RUNS / "v2426_a_late_paired_observation"
CASE = "visible_crossing_A"
TICKS = tuple(range(3750,5501,250))
PULSES = (2100,2600,3000,3400,3800)


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name,path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def test(run, previous, exact, arm):
    root=PARENT/arm
    run.entry.OUT=root
    scope=root/CASE/"PEEK/drive"
    vehicle=scope/"vehicle"
    read=run.ref.read
    setup=read(vehicle/"SETUP.json")
    task=read(root/"CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    actual=read(scope/"RESULT.json")
    assert actual["termination"]=="LATE_OBSERVATION_COMPLETED"
    assert read(scope/"PREFIX_AUDIT.json")["same_measured_prefix_native"]==2750
    commands=read(vehicle/"BODY_COMMANDS.json")
    with gzip.open(vehicle/"SENSORS.json.gz","rt") as stream:
        observations=json.load(stream)
    gate=run.Gate(setup)
    actuator=exact.exact_adapter(run.ref,setup)
    rows,index=[],0
    actor=setup["actor"]
    with np.load(vehicle/"NATIVE_TRACE.npz",allow_pickle=False) as trace:
        q,v,ctrl=trace["qpos"],trace["qvel"],trace["ctrl"][:,setup["actuator_ids"]]
        assert np.max(abs(exact.actor_at(actor,trace["time"])-trace["mocap_pos"][:,0,:2]))<=1e-7
        for scan in observations:
            tick=scan["native_tick"]
            if tick>TICKS[-1]:
                break
            gate.observe(scan)
            if tick not in TICKS:
                continue
            while index<tick:
                assert np.array_equal(actuator.compute(*commands[index][1:]),ctrl[index]),index
                index+=1
            settled=run.online.rules.settled(v[tick-run.online.rules.SETTLED_WINDOW:tick])
            measurement={"native_tick":tick,"measured_settled":bool(settled),
                         "actual_body_xy":q[tick-1,:2].tolist(),"actions":[]}
            if gate.estimate is not None:
                cells=np.asarray(gate.estimate["outer_state_cells"])
                measurement["observed_xy_outer"]=[cells[:,0,:].min(axis=0).tolist(),cells[:,1,:].max(axis=0).tolist()]
            if settled and gate.estimate is not None:
                origin=run.ref.origin_module.physical_origin(q[tick-1],v[tick-1],actuator)
                candidate=[duration for duration in PULSES if tick+duration<=task["normal_native_cap"]]
                actions=[previous.certificate(run,exact,gate,origin,scan["time"],duration,task,actor)
                         for duration in candidate]
                assert all(a["broad_coverage_excess_m"]<=1e-7 and
                           a.get("dense",{}).get("coverage_excess_m",0.)<=1e-7 for a in actions)
                for action in actions:
                    action["future_evaluator_ticks_beyond_archive"]=max(0,tick+action["pulse_native"]+2200-actual["actual_native"])
                measurement["actions"]=actions
            rows.append(measurement)
    assert tuple(row["native_tick"] for row in rows)==TICKS
    admissible=[]
    for row in rows:
        for action in row["actions"]:
            dense = action.get("dense",{})
            if dense.get("goal_admitted"):
                admissible.append({"native_tick":row["native_tick"],"pulse_native":action["pulse_native"],
                                   "dense_actor_lower_m":dense["actor_lower_m"],
                                   "goal_distance_m":action["terminal_distance_m"]})
    return {"arm":arm,"captured_physical_steps":actual["actual_native"],
            "rows":rows,"causal_dense_admissions":admissible}


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    source=json.loads((OUT/"SOURCE_READBACK.json").read_text())["files"]
    assert all(hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==sha for path,sha in source.items())
    run=load(EXP/"v2390_dense_causal_prospective/run.py")
    previous=load(EXP/"v2414_a_observation_first_dense/screen.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    with (RUNS/"v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        RUNS/"v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner,plant):
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        rows=[test(run,previous,exact,arm) for arm in ("stationary","active")]
    with (OUT/"drive/RESULT.json").open("x") as f:
        json.dump({"cases":rows,"new_physical_steps":0,"new_formal_tasks":0},f,allow_nan=False,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
