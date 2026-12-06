"""Inject one checked periodic forecast into the original causal reference."""
import gzip
import json

import numpy as np

from dispatch import EXP,LIVE,SCREEN,load

mover = load(EXP/"v2532_heldout_dynamic_live_reference/run.py")
periodic = load(EXP/"v2361_crossing_periodic_constraint_tube/tube.py")


def intersect(forecast, interval):
    if interval is None:
        return None
    lo,hi=forecast["lo"].copy(),forecast["hi"].copy()
    lo[:,:,1]=np.maximum(lo[:,:,1],interval[0][:,None])
    hi[:,:,1]=np.minimum(hi[:,:,1],interval[1][:,None])
    valid=(lo<=hi).all(axis=2)
    if not valid.any(axis=1).all():
        return None
    first=valid.argmax(axis=1)
    rows=np.arange(len(lo))
    return {**forecast,"lo":np.where(valid[:,:,None],lo,lo[rows,first][:,None,:]),
            "hi":np.where(valid[:,:,None],hi,hi[rows,first][:,None,:])}


def bind(key):
    config=json.loads((SCREEN/"drive/RESULT.json").read_bytes())["conditions"][key]
    assert config["qualified_refinement"]
    original=LIVE/key/"drive/vehicle"
    target=config["native"]
    driver,dense,fixed,geometry=mover.modules()
    previous=dense.ref.GATES["RP-CCR-AXIS"]
    original_evaluate=mover.certificate.evaluate

    class HistoryGate(previous):
        def __init__(self,setup):
            super().__init__(setup)
            self.observation_trace=[]
            self.last_scan_native=None

        def observe(self,scan):
            super().observe(scan)
            self.last_scan_native=scan["native_tick"]
            if self.estimate is not None and scan["native_tick"]%50==0:
                cells=np.asarray(self.estimate["outer_state_cells"])
                self.observation_trace.append((scan["time"],cells[:,0,1].min(),cells[:,1,1].max()))

    dense.ref.GATES["RP-CCR-AXIS"]=HistoryGate

    def choose(production,root,command,actor,geom,forecast):
        proof,*detail=original_evaluate(production,root,command,actor,geom,forecast)
        if root["native_tick"]!=target:
            return proof,*detail
        assert actor.last_scan_native==target and proof==config["baseline"],(root["native_tick"],proof)
        from adaptive import TIMES

        clock=root["sim_time"]
        history=[row for row in actor.observation_trace if row[0]>=clock-40.]
        narrowed=intersect(forecast,periodic.bounds(history,clock+TIMES))
        assert narrowed is not None
        revised,*refined_detail=original_evaluate(production,root,command,actor,geom,narrowed)
        assert revised==config["refined"]
        if revised["admitted"]:
            forecast.update(narrowed)
        return {**revised,"periodic_refresh":True,"original_actor_stop_m":proof["actor_stop_m"]},*refined_detail

    mover.certificate.evaluate=choose
    mover.modules=lambda:(driver,dense,fixed,geometry)

    def validate_record(output,driver):
        rows=[json.loads(line) for line in (output/"MOVING_CERTIFICATES.jsonl").read_text().splitlines()]
        refreshes=[row for row in rows if row.get("certificate",{}).get("periodic_refresh")]
        assert len(refreshes)<=1
        with np.load(original/"NATIVE_TRACE.npz",allow_pickle=False) as data, np.load(
            output/"vehicle/NATIVE_TRACE.npz",allow_pickle=False,
        ) as current:
            normal=rows[-1]["normal_native"]
            tracked=min(target,normal)
            for name in ("qpos","qvel","ctrl","mocap_pos","mocap_quat","time"):
                assert np.array_equal(data[name][:tracked],current[name][:tracked]),name
        with gzip.open(original/"SENSORS.json.gz","rt") as old, gzip.open(
            output/"vehicle/SENSORS.json.gz","rt",
        ) as new:
            a,b=json.load(old),json.load(new)
            assert a[:tracked//5+1]==b[:tracked//5+1]
        assert (normal>target)==bool(refreshes)
        assert all(row["certificate"]["admitted"] for row in refreshes)
        driver.pilot.write(output/"PREFIX_DELTA.json",{
            "matched_live_prefix_native":tracked,"registered_refusal_native":target,
            "refreshes":refreshes,"additional_normal_native":max(0,normal-target),
        })

    return validate_record
