"""Close the complete preregistered period without changing actor conditions."""
import hashlib
import json
import math
import os

import numpy as np

from dispatch import BASELINE,EXP,OUT,REG,ROOT,TRACE,load


def read(path):
    return json.loads(path.read_bytes())


def main():
    assert os.sched_getaffinity(0)=={4}
    for file,sha in read(OUT/"SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT/file).read_bytes()).hexdigest()==sha,file
    reg=read(REG)
    original=read(BASELINE/"drive/RESULT.json")
    assert original["geometry_pass"]
    actor=reg["actor"]
    reference=load(EXP/"v2370_b_phase_reference_geometry/screen.py")
    with np.load(TRACE,allow_pickle=False) as trace,np.load(TRACE.with_name("INITIAL_STATE.npz"),allow_pickle=False) as state:
        poses,clock=trace["qpos"],trace["time"]
        pose=state["state"][1:1+poses.shape[1]]
    center,axis=np.asarray(actor["anchor_xy"]),np.asarray(actor["axis_xy"])
    stop=2200
    speed=max(actor["maximum_speed_m_s"],math.nextafter(actor["omega_rad_s"]*actor["amplitude_m"],math.inf))
    padding=.002+speed*reg["timing_uncertainty_s"]
    grid=list(original["all_delays"])
    assert [row["delay_s"] for row in grid]==list(range(41))
    period=math.ceil(math.tau/actor["omega_rad_s"])
    for seconds in range(41,period+1):
        wait=np.arange(seconds*100+1)*.01
        station=np.broadcast_to(pose,(len(wait),len(pose)))
        entries={}
        for condition in reg["phases"]:
            phase=condition["phase_rad"]

            def position(time):
                return center+(actor["amplitude_m"]*np.sin(actor["omega_rad_s"]*time+phase))[:,None]*axis

            held=reference.clearance(station,position(wait),actor)
            moving=reference.clearance(poses,position(clock+seconds),actor)
            entries[condition["key"]]={"initial_hold_m":float(held.min())-padding-speed*.005,
                "motion_m":float(moving[:-stop].min())-padding,"full_stop_m":float(moving[-stop:].min())-padding}
        grid.append({"delay_s":seconds,"both_phases_lower_m":min(min(e.values()) for e in entries.values()),
                     "details":entries})
    floor=reg["forecast_floor_m"]
    individual={}
    for phase in reg["phases"]:
        key=phase["key"]
        rows=[{"seconds":r["delay_s"],"lower_m":min(r["details"][key].values())} for r in grid]
        eligible=[r for r in rows if r["lower_m"]>=floor]
        individual[key]={"first":eligible[0] if eligible else None,"qualifying_integer_delays":len(eligible),
                         "max_bound":max(rows,key=lambda r:r["lower_m"])}
    common=next((row for row in grid if row["both_phases_lower_m"]>=floor),None)
    result={"registered_phases":reg["phases"],"reused_archived_delays":41,"additional_delays":len(grid)-41,
        "individual_windows":individual,"earliest_common_delay":common,"all_delays":grid,
        "forecast_floor_m":floor,"period_end_integer_s":period,"new_physical_steps":0,"new_formal_outcomes":0}
    with (OUT/"drive/RESULT.json").open("x") as stream:
        json.dump(result,stream,indent=2,allow_nan=False)
        stream.write("\n")


if __name__=="__main__":
    main()
