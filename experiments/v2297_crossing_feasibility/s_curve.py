"""Check a distinct development S-route with the original Phase crossing actor."""
import json
import math
import os

import numpy as np

from screen import CURRENT, KNOWN, OUT, circle_clearance, geometry, route_clearance


def main():
    assert os.sched_getaffinity(0)=={4}
    known=json.loads(KNOWN.read_text())
    actor=json.loads(CURRENT.read_text())["actor"]
    x=np.linspace(-1.40,4.0,217)
    lo,hi=.65,3.60
    u=np.clip((x-lo)/(hi-lo),0,1)
    drop=1.01
    y=-.85-drop*(10*u**3-15*u**4+6*u**5)
    slope=-drop*(30*u**2-60*u**3+30*u**4)/(hi-lo)
    yaw=np.arctan(slope)
    path=np.column_stack((x,y,yaw))
    static_bound=route_clearance(path,known,geometry)
    ds=np.linalg.norm(np.diff(path[:,:2],axis=0),axis=1)
    arc=np.r_[0.,np.cumsum(ds)]
    curves=np.abs(np.diff(yaw)/ds)
    start_body=path[0,:2]+.30*np.array([math.cos(yaw[0]),math.sin(yaw[0])])
    goal_body=path[-1,:2]+.30*np.array([math.cos(yaw[-1]),math.sin(yaw[-1])])
    assert math.dist(start_body,actor["anchor_xy"])>=3.60
    assert math.dist(goal_body,actor["anchor_xy"])>=1.40
    period=math.tau/actor["omega_rad_s"]
    variants=[]
    for speed in (.07,.08):
        t=np.linspace(0,arc[-1]/speed,math.ceil(arc[-1]/speed/.025)+1)
        poses=np.column_stack([np.interp(t*speed,arc,p) for p in (x,y,yaw)])
        sampled=[]
        for phase in np.linspace(0,math.tau,16,endpoint=False):
            direct,_=circle_clearance(t,poses,actor,float(phase))
            delays=[]
            for wait in (period/4,period/2,period*3/4):
                minima=[]
                for tweak in (-.5,0.,.5):
                    time=wait+tweak
                    approach,_=circle_clearance(t+time,poses,actor,float(phase))
                    stop,_=circle_clearance(np.linspace(t[-1]+time,t[-1]+time+22,441),
                                                np.repeat(poses[-1:,:],441,axis=0),actor,float(phase))
                    count=math.ceil(time/.05)+1
                    parked,_=circle_clearance(np.linspace(0,time,count),
                                                np.repeat(poses[:1,:],count,axis=0),actor,float(phase))
                    minima.append(float(min(approach.min()-.003,parked.min()-.002,stop.min()-.002,static_bound)))
                robust=min(minima)-actor["maximum_speed_m_s"]*.25
                delays.append({"wait_s":wait,"robust_geometry_lower_m":robust})
            sampled.append({"phase_rad":float(phase),"direct_min_m":float(direct.min()),"delay_witnesses":delays})
        eligible=[sample for sample in sampled if sample["direct_min_m"]<.15
                  and max(r["robust_geometry_lower_m"] for r in sample["delay_witnesses"])>=.15]
        variants.append({"speed_m_s":speed,"nominal_seconds":float(t[-1]),
                         "phase_samples":sampled,"wait_exposure_contrasts":eligible})
    report={"physical_steps":0,"nominal_reference_pose_only":True,
            "start_body":start_body.tolist(),"goal_body":goal_body.tolist(),
            "nominal_static_continuous_lower_m":static_bound,
            "sampled_maximum_curvature_inverse_m":float(curves.max()),
            "static_and_curvature_screen_pass":bool(static_bound>=.22 and curves.max()<=1/1.32),
            "variants":variants,"route":path.tolist()}
    with (OUT/"S_CURVE.json").open("x") as f:
        json.dump(report,f,indent=2,allow_nan=False)
    print(static_bound,curves.max(),[(r["speed_m_s"],len(r["wait_exposure_contrasts"]))for r in variants])


if __name__=="__main__":
    main()
