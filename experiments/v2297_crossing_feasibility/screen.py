"""Geometry-only exposure design with the existing Phase actor and static map."""
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"runs/v2297_crossing_feasibility"
PARENT=ROOT/"runs/v2282_paired_long_horizon/route_repair_common_02"
CURRENT=ROOT/"runs/v2290_mppi_common_route/drive/vehicle/SETUP.json"
sys.path.insert(0,str(ROOT/"experiments/v2282_paired_long_horizon"))
from prepare_route import KNOWN, route_clearance, sha
sys.path.insert(0,str(ROOT/"experiments/v855_renewal_worker"))
import exact_footprint as geometry


def bump(route, lift):
    path=route.copy()
    x=route[:,0]
    region=(x>0.8)&(x<4.0)
    progress=(x[region]-.8)/3.2
    path[region,1]+=lift*np.sin(np.pi*progress)**2
    derivative=lift*np.pi/3.2*np.sin(2*np.pi*progress)
    old=route[region,2]
    path[region,2]=np.arctan2(np.sin(old)+derivative*np.cos(old),np.cos(old))
    return path


def circle_clearance(t, pose, actor, phase):
    center=pose[:,:2]+.30*np.column_stack((np.cos(pose[:,2]),np.sin(pose[:,2])))
    actor_xy=np.asarray(actor["anchor_xy"])+(
        actor["amplitude_m"]*np.sin(actor["omega_rad_s"]*t+phase))[:,None]*np.asarray(actor["axis_xy"])
    delta=actor_xy-center
    c,s=np.cos(pose[:,2]),np.sin(pose[:,2])
    q=np.abs(np.column_stack((c*delta[:,0]+s*delta[:,1],-s*delta[:,0]+c*delta[:,1])))-[.44,.375]
    signed=np.where(np.max(q,axis=1)<=0,np.max(q,axis=1),np.linalg.norm(np.maximum(q,0),axis=1))
    return signed-actor["radius_m"],np.linalg.norm(delta,axis=1)


def main():
    assert os.sched_getaffinity(0)=={4}
    route=np.asarray(json.loads((PARENT/"PUBLIC_ROUTE.json").read_text())["path"])
    known=json.loads(KNOWN.read_text())
    actor=json.loads(CURRENT.read_text())["actor"]
    results=[]
    nominal_speed=.08
    sample_dt=.025
    period=math.tau/actor["omega_rad_s"]
    for lift in (0.,.12,.18,.24):
        path=bump(route,lift)
        distance=np.linalg.norm(np.diff(path[:,:2],axis=0),axis=1)
        yaw=np.unwrap(path[:,2])
        static=route_clearance(path,known,geometry)
        curvature=float(np.max(np.abs(np.diff(yaw)/distance)))
        length=np.r_[0.,np.cumsum(distance)]
        stop=length[-1]/nominal_speed
        t=np.linspace(0,stop,math.ceil(stop/sample_dt)+1)
        pose=np.column_stack([np.interp(t*nominal_speed,length,channel)
                              for channel in (path[:,0],path[:,1],yaw)])
        # A Lipschitz reserve covers motion between each pair of time samples.
        speed_bound=nominal_speed*(1+math.hypot(.74,.375)*curvature)+actor["maximum_speed_m_s"]
        buffer=speed_bound*sample_dt/2
        rows=[]
        for phase in np.linspace(0,math.tau,8,endpoint=False):
            for wait in (0.,period/4,period/2,3*period/4):
                clearance,dist=circle_clearance(t+wait,pose,actor,phase)
                terminal=np.repeat(pose[-1:,:],441,axis=0)
                stationary,_=circle_clearance(np.linspace(stop+wait,stop+wait+22,441),terminal,actor,phase)
                wait_times=np.linspace(0,wait,math.ceil(wait/.05)+1)
                initial=np.repeat(pose[:1,:],len(wait_times),axis=0)
                waiting,_=circle_clearance(wait_times,initial,actor,phase)
                worst=float(np.min(clearance))
                verified=float(min(worst-buffer,np.min(stationary)-.002,np.min(waiting)-.002,static))
                rows.append({"phase_rad":float(phase),"wait_s":wait,"nominal_drive_sample_clearance_m":worst,
                             "continuous_nominal_lower_m":verified,"closest_actor_center_m":float(np.min(dist)),
                             "reaches_sensing_range":bool(np.min(dist)<3.0)})
        contrasts=[]
        for nominal in [r for r in rows if r["wait_s"]==0 and r["nominal_drive_sample_clearance_m"]<.15]:
            recoveries=[r for r in rows if r["phase_rad"]==nominal["phase_rad"] and r["wait_s"]>0
                        and r["continuous_nominal_lower_m"]>=.15]
            if recoveries:
                contrasts.append({"phase_rad":nominal["phase_rad"],"without_wait_m":nominal["nominal_drive_sample_clearance_m"],
                    "wait_witness":recoveries[0]})
        results.append({"lift_m":lift,"static_continuous_lower_m":static,"curvature_proxy_maximum_inverse_m":curvature,
                        "practical_geometry_screen":bool(static>=.22 and curvature<=1/1.32),
                        "samples":rows,"wait_contrasts":contrasts})
    proof={"models":0,"physical_steps":0,"field_sha256":sha(KNOWN),
           "path_sha256":sha(PARENT/"PUBLIC_ROUTE.json"),"actor_setup_sha256":sha(CURRENT),
           "includes_pose_dynamics":False,"all_counterfactual_actor_parameters_evaluator_only":True,
           "results":results}
    with (OUT/"GEOMETRY.json").open("x") as f:
        json.dump(proof,f,indent=2,allow_nan=False)
    for row in results:
        print(row["lift_m"],row["static_continuous_lower_m"],row["curvature_proxy_maximum_inverse_m"],
              row["practical_geometry_screen"],"wait contrasts",len(row["wait_contrasts"]))


if __name__=="__main__":
    main()
