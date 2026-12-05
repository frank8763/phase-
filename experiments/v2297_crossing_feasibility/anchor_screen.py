"""Test two explicitly new actor anchors while preserving the public route."""
import json
import math
import os

import numpy as np

from screen import CURRENT, KNOWN, OUT, PARENT, circle_clearance, geometry, route_clearance


def main():
    assert os.sched_getaffinity(0)=={4}
    route=np.asarray(json.loads((PARENT/"PUBLIC_ROUTE.json").read_text())["path"])
    known=json.loads(KNOWN.read_text())
    base=json.loads(CURRENT.read_text())["actor"]
    ds=np.linalg.norm(np.diff(route[:,:2],axis=0),axis=1)
    arc=np.r_[0.,np.cumsum(ds)]
    speed=.08
    stop_s=arc[-1]/speed
    t=np.linspace(0,stop_s,math.ceil(stop_s/.025)+1)
    pose=np.column_stack([np.interp(t*speed,arc,channel) for channel in
                          (route[:,0],route[:,1],np.unwrap(route[:,2]))])
    half_upper=route_clearance(route,known,geometry)
    period=math.tau/base["omega_rad_s"]
    start=np.array((-4.,-2.))
    goal=np.array((4.,-2.))
    out=[]
    for key, anchor in (("crossing_A",[2.75,-1.20]),("crossing_B",[2.65,-1.30])):
        actor=dict(base,anchor_xy=anchor)
        base_distance=float(np.linalg.norm(start-anchor))
        goal_distance=float(np.linalg.norm(goal-anchor))
        # Verify the actual swept disc against committed known rectangles
        # and circles, from the same explicitly time-varying actor formula.
        axis=np.asarray(actor["axis_xy"])
        sweep=np.asarray(anchor)+np.linspace(-actor["amplitude_m"],actor["amplitude_m"],101)[:,None]*axis
        rect=np.asarray(known["known_rectangles"])
        cir=np.asarray(known["known_circles"])
        clearance_rect=np.linalg.norm(np.maximum(np.abs(sweep[:,None,:]-rect[None,:,:2])-rect[None,:,2:],0),axis=2)
        clearance_circle=np.linalg.norm(sweep[:,None,:]-cir[None,:,:2],axis=2)-cir[None,:,2]
        swept_lower=float(min(clearance_rect.min(),clearance_circle.min()) - actor["radius_m"]-.0025)
        assert base_distance>=3.6 and goal_distance>=1.4 and swept_lower>=.50
        contrasts=[]
        for phase in np.linspace(0,math.tau,8,endpoint=False):
            drive,_=circle_clearance(t,pose,actor,float(phase))
            if np.min(drive)>=.15:
                continue
            for wait in (period/4,period/2,3*period/4):
                worst=[]
                for delta in (-.5,0.,.5):
                    delay=wait+delta
                    actual,dist=circle_clearance(t+delay,pose,actor,float(phase))
                    parked,_=circle_clearance(np.linspace(stop_s+delay,stop_s+delay+22,441),
                        np.repeat(pose[-1:,:],441,axis=0),actor,float(phase))
                    count=math.ceil(delay/.05)+1
                    waited,_=circle_clearance(np.linspace(0,delay,count),
                        np.repeat(pose[:1,:],count,axis=0),actor,float(phase))
                    worst.append(float(min(actual.min()-.003,parked.min()-.002,
                                           waited.min()-.002,half_upper)))
                robust=min(worst)-actor["maximum_speed_m_s"]*.25
                if robust>=.15:
                    first=int(np.flatnonzero(drive<.15)[0])
                    contrasts.append({"phase_rad":float(phase),"no_wait_sample_clearance_m":float(drive.min()),
                       "first_direct_conflict_time_s":float(t[first]),"wait_s":wait,
                       "robust_geometry_only_lower_m":robust,
                       "tolerated_wait_deviation_s":.5,
                       "candidate_motion_is_open_loop_geometry_only":True})
                    break
        out.append({"id":key,"anchor_xy":anchor,"swept_center_to_known_obstacle_lower_m":swept_lower,
                    "initial_actor_center_distance_m":base_distance,"oracle_static_path_lower_m":half_upper,
                    "eligible_wait_contrasts":contrasts})
    proof={"new_actor_layouts":out,"physical_steps":0,"reference_vehicle_not_executed":True,
           "counterfactual_data_is_not_online_input":True}
    with (OUT/"ANCHOR_SCREEN.json").open("x") as f:
        json.dump(proof,f,indent=2,allow_nan=False)
    print([(r["id"],r["swept_center_to_known_obstacle_lower_m"],len(r["eligible_wait_contrasts"])) for r in out])


if __name__=="__main__":
    main()
