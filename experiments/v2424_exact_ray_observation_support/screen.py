"""Evaluate new causal input intervals on the old full predicted trajectories."""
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
OUT = RUNS / "v2424_exact_ray_observation_support"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name,path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    manifest = json.loads((OUT/"SOURCE_READBACK.json").read_text())["files"]
    assert all(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==sha for name,sha in manifest.items())
    ray = load(HERE/"rays.py")
    prior = load(EXP/"v2423_periodic_strip_support/screen.py")
    run = load(EXP/"v2390_dense_causal_prospective/run.py")
    outer_gate = run.Gate
    exact = load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    previous = load(EXP/"v2414_a_observation_first_dense/screen.py")
    measurements = []

    class TightGate(outer_gate):
        def observe(self, scan):
            number = len(self.history)
            super().observe(scan)
            if len(self.history)==number:
                return
            cells = np.asarray(self.estimate["outer_state_cells"])
            lo,hi = cells[:,0,:].min(axis=0),cells[:,1,:].max(axis=0)
            low,high,stats = ray.contract(scan,self.rect,self.circ,lo,hi)
            measurements.append({"native_tick":scan["native_tick"],"time":scan["time"],
                                 "refined_xy":[low,high],"original_y":[float(lo[1]),float(hi[1])],**stats})

    class Projection:
        @staticmethod
        def bounds(reference, history, future):
            by_time = {row["time"]:row for row in measurements}
            data = []
            for tick, lo, hi in history:
                row = by_time[tick]["refined_xy"]
                data.append((tick,max(lo,row[0][1]),min(hi,row[1][1])))
            refined = reference.bounds(data,future)
            return (*refined,{"history_frames":len(data)}) if refined is not None else None

    run.Gate = TightGate
    parent = run.ref.read(prior.PARENT/"drive/RESULT.json")
    results = []
    with (RUNS/"v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        RUNS/"v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner,plant):
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for scope,active in ((prior.OLD,False),(prior.ACTIVE,True)):
            measurements.clear()
            computed = prior.test(run,exact,previous,Projection,parent,scope,active)
            location = scope / prior.CASE / ("PEEK/drive" if active else "REFERENCE/drive") / "vehicle"
            setup = run.ref.read(location/"SETUP.json")
            with gzip.open(location/"SENSORS.json.gz","rt") as stream:
                scans = json.load(stream)
            for row in measurements:
                scan = scans[row["native_tick"]//5]
                assert scan["time"] == row["time"]
                actual_xy = exact.actor_at(setup["actor"],np.array([row["time"]]))[0]
                error = ray.audit_clean(scan,setup["known"]["known_rectangles"],
                                        setup["known"]["known_circles"],actual_xy)
                row["clean_ray_backend_error_m"] = error
                assert error <= 2e-7
                lo,hi = row["refined_xy"]
                excess = max(0.,float(np.maximum(np.asarray(lo)-actual_xy,actual_xy-np.asarray(hi)).max()))
                assert excess<=1e-7
                row["evaluator_position_excess_m"] = excess
            computed["measured_position_contracts"] = list(measurements)
            results.append(computed)
    with (OUT/"drive/RESULT.json").open("x") as stream:
        json.dump({"cases":results,"new_physical_steps":0,"new_formal_tasks":0},stream,indent=2,allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
