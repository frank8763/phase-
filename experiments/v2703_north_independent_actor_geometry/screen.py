"""Screen the preregistered distinct dynamic geometry without new integration."""
import hashlib
import json
import math
import os

import numpy as np

from dispatch import EXP,OUT,REFERENCE,REG,ROOT,TRACE,load

DT=.01


def read(path):
    return json.loads(path.read_bytes())


def point_clearance(points,rectangles,circles):
    bound = 5.-abs(points).max(axis=1)
    for x,y,hx,hy in rectangles:
        bound=np.minimum(bound,np.linalg.norm(np.maximum(abs(points-[x,y])-[hx,hy],0.),axis=1))
    for x,y,radius in circles:
        bound=np.minimum(bound,np.linalg.norm(points-[x,y],axis=1)-radius)
    return bound


def main():
    assert os.sched_getaffinity(0)=={4}
    for file,expected in read(OUT/"SOURCE_READBACK.json")["files"].items():
        assert hashlib.sha256((ROOT/file).read_bytes()).hexdigest()==expected,file
    protocol=read(REG)
    actor=protocol["actor"]
    model=load(EXP/"v2370_b_phase_reference_geometry/screen.py")
    setup=read(TRACE.with_name("SETUP.json"))
    result=read(REFERENCE/"RESULT.json")
    with np.load(TRACE,allow_pickle=False) as f, np.load(TRACE.with_name("INITIAL_STATE.npz"),allow_pickle=False) as zero:
        q,clock=f["qpos"],f["time"]
        origin=zero["state"][1:1+q.shape[1]]
    assert result["stop_native"]==2200 and len(q)==result["physical_steps"]
    assert np.allclose(np.diff(clock),DT,rtol=0,atol=1e-10)
    center,axis=np.asarray(actor["anchor_xy"]),np.asarray(actor["axis_xy"])
    sweep=np.linspace(-actor["amplitude_m"],actor["amplitude_m"],2201)
    centers=center+sweep[:,None]*axis
    dust=(sweep[1]-sweep[0])/2.
    known=setup["known"]
    world=float(point_clearance(centers,known["known_rectangles"],known["known_circles"]).min())-actor["radius_m"]-dust
    protected=float(np.linalg.norm(np.maximum(abs(centers)-.8,0.),axis=1).min())-actor["radius_m"]-dust
    start_distance=float(np.linalg.norm(origin[:2]-center))
    speed=max(actor["maximum_speed_m_s"],math.nextafter(actor["amplitude_m"]*actor["omega_rad_s"],math.inf))
    padding=.002+speed*protocol["timing_uncertainty_s"]
    first,last=protocol["departure_delay_seconds"]
    all_results=[]
    for seconds in range(first,last+1):
        hold_clock=np.arange(seconds*100+1)*DT
        stationary=np.broadcast_to(origin,(len(hold_clock),len(origin)))
        checked={}
        for condition in protocol["phases"]:
            phase=condition["phase_rad"]

            def at(time):
                return center+(actor["amplitude_m"]*np.sin(actor["omega_rad_s"]*time+phase))[:,None]*axis

            holding=model.clearance(stationary,at(hold_clock),actor)
            move=model.clearance(q,at(clock+seconds),actor)
            checked[condition["key"]]={"initial_hold_m":float(holding.min())-padding-speed*DT/2,
                                      "motion_m":float(move[:-2200].min())-padding,
                                      "full_stop_m":float(move[-2200:].min())-padding}
        floor=min(x for phase in checked.values() for x in phase.values())
        all_results.append({"delay_s":seconds,"both_phases_lower_m":floor,"details":checked})
    first_common=next((row for row in all_results if row["both_phases_lower_m"]>=protocol["forecast_floor_m"]),None)
    geometry_pass=min(world,protected)>=protocol["physical_floor_m"] and 1.2<start_distance<3.
    individual = {item["key"]: next((row for row in all_results
                  if min(row["details"][item["key"]].values()) >= protocol["forecast_floor_m"]), None)
                  for item in protocol["phases"]}
    out={"reference":protocol["layout"],"actor_sweep_static_lower_m":world,
         "actor_sweep_protected_junction_lower_m":protected,"initial_actor_center_distance_m":start_distance,
         "earliest_common_delay":first_common, "earliest_individual_delays":individual,"geometry_pass":geometry_pass,
         "physical_qualification_eligible":geometry_pass and first_common is not None,
         "reference_static_minimum_measured_m":result["minimum_clearance_m"],
         "registered_phases":protocol["phases"],"all_delays":all_results,
         "new_physical_steps":0,"new_formal_results":0}
    with (OUT/"drive/RESULT.json").open("x") as stream:
        json.dump(out,stream,indent=2,allow_nan=False)
        stream.write("\n")


if __name__=="__main__":
    main()
