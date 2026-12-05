"""Evaluate full-brake start requests using the two actual first packets."""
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
OUT = RUNS / "v2420_a_active_observation_admission"
REQUESTS = (0, 250, 500)


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def check(run, prev, exact, case, desired):
    scope = RUNS / case / "visible_crossing_A/REFERENCE/drive/vehicle"
    setup = run.ref.read(scope / "SETUP.json")
    task = run.ref.read(RUNS / case / "TASKS.json")["tasks"]["visible_crossing_A"]
    run.entry.OUT = RUNS / prev.SOURCES[case]
    gate = run.Gate(setup)
    with gzip.open(scope / "SENSORS.json.gz", "rt") as stream:
        packet = json.load(stream)[0]
    assert packet["native_tick"] == 0 and packet["time"] == 0.
    gate.observe(packet)
    assert gate.estimate is not None
    with np.load(scope / "INITIAL_STATE.npz", allow_pickle=False) as reset, np.load(
        scope / "NATIVE_TRACE.npz", allow_pickle=False,
    ) as native:
        state = reset["state"]
        nq, nv = native["qpos"].shape[1], native["qvel"].shape[1]
        actor_recorded = native["mocap_pos"][:,0,:2]
        assert np.max(abs(exact.actor_at(setup["actor"],native["time"])-actor_recorded)) <= 1e-7
        adapter = exact.exact_adapter(run.ref, setup)
        origin = run.ref.origin_module.physical_origin(state[1:1+nq], state[1+nq:1+nq+nv], adapter)
    result = {}
    for pulse in REQUESTS:
        run.online.branch.PULSE = pulse
        proof, poses, lo, hi = run.base_certificate(gate, origin, packet["time"])
        assert len(poses) == pulse+2201 and proof["stop_native"] == 2200
        truth = exact.actor_at(setup["actor"], .01*np.arange(len(poses)))
        coverage = prev.actor_coverage(lo, hi, truth)
        target = np.array(task["start_xy"])+[pulse*.0008,0.]
        error = float(np.linalg.norm(poses[-1,:2]-target))
        result[str(pulse)] = {"proof":proof,"terminal_xy":poses[-1,:2].tolist(),
                              "target_offset_error_m":error,"observed_actor_coverage_excess_m":coverage,
                              "passed":bool(proof["admitted"] and coverage<=1e-7 and error<=.025)}
    return {"source":case,"registered_observation_native":desired,
            "initial_peek_and_complete_stop_passed":result[str(desired)]["passed"],"requests":result}


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    manifest = json.loads((OUT / "SOURCE_READBACK.json").read_text())["files"]
    assert all(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==sha for name,sha in manifest.items())
    run = load(EXP / "v2390_dense_causal_prospective/run.py")
    prev = load(EXP / "v2414_a_observation_first_dense/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    with (RUNS / "v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        RUNS / "v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner,plant):
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        rows = [check(run,prev,exact,case,pulse) for case,pulse in zip(prev.SOURCES,(250,500),strict=True)]
    with (OUT/"drive/RESULT.json").open("x") as f:
        json.dump({"cases":rows,"new_physical_steps":0,"new_formal_tasks":0},f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    main()
