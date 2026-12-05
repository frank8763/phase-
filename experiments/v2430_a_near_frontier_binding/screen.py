"""Measure feasible certified progress while retaining a complete stop."""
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
OUT = RUNS / "v2430_a_near_frontier_binding"
PARENT = RUNS / "v2426_a_late_paired_observation"
TICK = 3750
PULSES = tuple(range(0,2001,250))
CHECKPOINTS = (.35,)


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name,path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def compare(run, previous, exact, arm):
    read = run.ref.read
    scope = PARENT / arm
    drive = scope / previous.CASE / "PEEK/drive"
    source = drive / "vehicle"
    setup = read(source/"SETUP.json")
    task = read(scope/"CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    run.entry.OUT = scope
    assert read(drive / "TRAJECTORY_AUDIT.json")["passed"]
    gate = run.Gate(setup)
    adapter = exact.exact_adapter(run.ref,setup)
    with gzip.open(source/"SENSORS.json.gz","rt") as stream:
        measurements = json.load(stream)
    for scan in measurements[:TICK//5+1]:
        gate.observe(scan)
    stamp = measurements[TICK//5]["time"]
    commands = read(source/"BODY_COMMANDS.json")
    with np.load(source/"NATIVE_TRACE.npz",allow_pickle=False) as trace:
        q, v, ctrl = trace["qpos"],trace["qvel"],trace["ctrl"][:,setup["actuator_ids"]]
        for index, command in enumerate(commands[:TICK]):
            assert np.array_equal(adapter.compute(*command[1:]),ctrl[index]),index
        origin = run.ref.origin_module.physical_origin(q[TICK-1],v[TICK-1],adapter)
        start = q[TICK-1,:2]
        actor = setup["actor"]
        assert np.max(abs(exact.actor_at(actor,trace["time"])-trace["mocap_pos"][:,0,:2]))<=1e-7
    offsets = .01*np.arange(PULSES[-1]+run.STOP+1)
    times = stamp+offsets
    history = [row for row in gate.history if row[0]>=stamp-40.]
    narrow = run.refined.bounds(history,times)
    assert narrow is not None
    geometry = run.online.branch.screen
    rows = []
    for pulse in PULSES:
        run.online.branch.PULSE = pulse
        proof,poses,lo,hi=run.base_certificate(gate,origin,stamp)
        count = pulse+run.STOP+1
        assert len(poses)==count and proof["stop_native"]==2200
        low, high = lo.min(axis=1), hi.max(axis=1)
        low[:,1]=np.maximum(low[:,1],narrow[0][:count])
        high[:,1]=np.minimum(high[:,1],narrow[1][:count])
        assert np.all(low<=high)
        actor_m = float(geometry.GEOMETRY.dynamic_lower(geometry.motion_tracker,
                       gate.footprint,poses[:,:3],low[:,None,:],high[:,None,:]).min()-.002)
        truth = exact.actor_at(actor,times[:count])
        assert previous.actor_coverage(lo,hi,truth)<=1e-7
        excess = previous.actor_coverage(low[:,None,:],high[:,None,:],truth)
        assert excess<=1e-7
        moved = float(poses[-1,0]-start[0])
        admit = proof["legal_and_settled"] and min(actor_m,proof["static_m"])>=proof["floor_m"]
        rows.append({"pulse_native":pulse,"predicted_forward_displacement_m":moved,
                     "predicted_terminal_xy":poses[-1,:2].tolist(),"broad":proof,
                     "dense_actor_lower_m": actor_m,"dense_admitted":bool(admit),
                     "dense_coverage_excess_m":excess,
                     "goal_distance_m":float(np.linalg.norm(poses[-1,:2]-task["goal_xy"]))})
    frontier = max((r for r in rows if r["dense_admitted"]),key=lambda r:r["predicted_forward_displacement_m"],default=None)
    choices = {str(target): next((r for r in rows if r["dense_admitted"] and
                    r["predicted_forward_displacement_m"]>=target),None) for target in CHECKPOINTS}
    return {"viewpoint":arm,"native_tick":TICK,
            "checks":rows,"dense_frontier":frontier,"earliest_registered_checkpoints":choices}


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    files=json.loads((OUT/"SOURCE_READBACK.json").read_text())["files"]
    assert all(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==sha for name,sha in files.items())
    run=load(EXP/"v2390_dense_causal_prospective/run.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    previous=load(EXP/"v2414_a_observation_first_dense/screen.py")
    with (RUNS/"v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        RUNS/"v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner,plant):
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        cases=[compare(run,previous,exact,arm) for arm in ("stationary","active")]
    shared = [p for p in PULSES if all(any(row["pulse_native"]==p and row["broad"]["admitted"] and
                 row["predicted_forward_displacement_m"]>=.35 for row in c["checks"]) for c in cases)]
    with (OUT/"drive/RESULT.json").open("x") as stream:
        json.dump({"cases":cases,"registered_shared_pulse":shared[0] if shared else None,
                   "new_formal_tasks":0,"new_physical_steps":0},stream,indent=2,allow_nan=False)
        stream.write("\n")


if __name__=="__main__":
    main()
