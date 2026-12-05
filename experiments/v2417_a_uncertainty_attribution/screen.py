"""Measure which actor-coordinate uncertainty blocks the two fixed A queries."""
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
OUT = RUNS / "v2417_a_uncertainty_attribution"
A_SCREEN = RUNS / "v2414_a_observation_first_dense"
ROOTS = (("v2356_crossing_a_visible_reference", 2750, 3400),
         ("v2362_crossing_a_second_visible_reference", 3000, 3000))


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def bracket(clearance, truth, floor, axes):
    size, failed = 0., .5
    true = truth[:, None, :]
    direction = np.array(axes)[None, None, :]
    assert clearance(true, true) >= floor
    if clearance(true-failed*direction, true+failed*direction) >= floor:
        return {"at_least_m": failed, "upper_m": None}
    for _ in range(16):
        middle = (size+failed)/2
        if clearance(true-middle*direction, true+middle*direction) >= floor:
            size = middle
        else:
            failed = middle
    return {"at_least_m": size, "upper_m": failed}


def evaluate(run, exact, prior, folder, tick, pulse, expected):
    path = RUNS / folder / prior.CASE / "REFERENCE/drive"
    scope = path / "vehicle"
    setup = run.ref.read(scope / "SETUP.json")
    task = run.ref.read((RUNS / folder / "TASKS.json"))["tasks"][prior.CASE]
    run.entry.OUT = RUNS / prior.SOURCES[folder]
    gate = run.Gate(setup)
    actuator = exact.exact_adapter(run.ref, setup)
    with gzip.open(scope / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    clock = None
    for item in scans:
        if item["native_tick"] > tick:
            break
        gate.observe(item)
        if item["native_tick"] == tick:
            clock = item["time"]
    assert clock is not None
    commands = run.ref.read(scope / "BODY_COMMANDS.json")
    with np.load(scope / "NATIVE_TRACE.npz", allow_pickle=False) as native:
        controls = native["ctrl"][:tick,setup["actuator_ids"]]
        for row, ctrl in zip(commands[:tick],controls,strict=True):
            assert np.array_equal(actuator.compute(*row[1:]),ctrl)
        origin = run.ref.origin_module.physical_origin(native["qpos"][tick-1], native["qvel"][tick-1], actuator)
    actual = prior.certificate(run, exact, gate, origin, clock, pulse, task, setup["actor"])
    assert actual == {name: value for name, value in expected.items() if name != "evaluator_ticks_beyond_archived_native"}
    assert actual["predicted_endpoint"] and actual["broad"]["legal_and_settled"]
    result, poses, lo, hi = run.base_certificate(gate, origin, clock)
    assert result == actual["broad"]
    times = clock+.01*np.arange(len(poses))
    truth = exact.actor_at(setup["actor"], times)
    past = [row for row in gate.history if row[0] >= clock-40.]
    low_y, high_y = run.refined.bounds(past, times)
    low, high = lo.min(axis=1), hi.max(axis=1)
    low[:,1] = np.maximum(low[:,1],low_y)
    high[:,1] = np.minimum(high[:,1],high_y)
    low, high = low[:,None,:], high[:,None,:]
    tool = run.online.branch.screen

    def clearance(lower, upper):
        return float(tool.GEOMETRY.dynamic_lower(tool.motion_tracker, gate.footprint,
                                                 poses[:,:3],lower,upper).min()-.002)
    floor = result["floor_m"]
    assert result["static_m"] >= floor
    dense = clearance(low,high)
    assert dense == actual["dense"]["actor_lower_m"]
    subsets = {"causal_dense": (low,high)}
    for axis, label in enumerate(("evaluator_x_only","evaluator_y_only")):
        a,b=low.copy(),high.copy()
        a[:,0,axis]=b[:,0,axis]=truth[:,axis]
        subsets[label]=(a,b)
    subsets["evaluator_both"]=(truth[:,None,:],truth[:,None,:])
    return {"source":folder,"native_tick":tick,"forward_native":pulse,"stop_native":2200,
            "original_clearance_floor_m":floor,"static_lower_m":result["static_m"],
            "positions":{name:{"actor_clearance_m":clearance(*bounds),
                                "passes_evaluation_only":clearance(*bounds)>=floor}
                         for name,bounds in subsets.items()},
            "largest_truth_centered_error":{name:bracket(clearance,truth,floor,axes)
                 for name,axes in (("x_only",(1,0)),("y_only",(0,1)),("x_and_y",(1,1)))},
            "dense_width_m_max":(high-low).max(axis=(0,1)).tolist()}


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    manifest=json.loads((OUT/"SOURCE_READBACK.json").read_text())["files"]
    assert all(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==sha for name,sha in manifest.items())
    run=load(EXP/"v2390_dense_causal_prospective/run.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    prior=load(EXP/"v2414_a_observation_first_dense/screen.py")
    choices={r["case"]:r for r in run.ref.read(A_SCREEN/"drive/RESULT.json")["cases"]}
    with (RUNS/"v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        RUNS/"v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner,plant):
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        rows=[]
        for folder,tick,pulse in ROOTS:
            root=next(r for r in choices[folder]["roots"] if r["native_tick"]==tick)
            expected=next(e for e in root["forward_actions"] if e["pulse_native"]==pulse)
            rows.append(evaluate(run,exact,prior,folder,tick,pulse,expected))
    with (OUT/"drive/RESULT.json").open("x") as f:
        json.dump({"cases":rows,"truth_authorized_only_offline":True,
                   "new_formal_tasks":0,"new_physical_steps":0},f,allow_nan=False,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
