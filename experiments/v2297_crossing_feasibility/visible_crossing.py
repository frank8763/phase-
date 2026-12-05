"""Check new initially visible actor cases without exporting an online policy."""
import json
import math
import os

import numpy as np

from screen import KNOWN, OUT, circle_clearance, geometry, route_clearance


def main():
    assert os.sched_getaffinity(0)=={4}
    known=json.loads(KNOWN.read_text())
    cases=[]
    for name,y,actor_x in (("visible_crossing_A",-2.0,-2.70),
                          ("visible_crossing_B",-1.7,-2.45)):
        start=[-4.,y]
        goal=[-1.2,y]
        path=np.column_stack((np.linspace(start[0]-.3,goal[0]-.3,113),
                              np.full(113,y),np.zeros(113)))
        static=route_clearance(path,known,geometry)
        actor={"anchor_xy":[actor_x,y],"axis_xy":[0.,1.],"amplitude_m":1.10,
               "omega_rad_s":.065,"radius_m":.10}
        speed=.08
        t=np.linspace(0,math.dist(start,goal)/speed,1401)
        pose=np.column_stack((start[0]-.3+speed*t,np.full(len(t),y),np.zeros(len(t))))
        span=np.linspace(y-actor["amplitude_m"],y+actor["amplitude_m"],441)
        actor_locations=np.column_stack((np.full(len(span),actor_x),span))
        rects=np.asarray(known["known_rectangles"])
        circles=np.asarray(known["known_circles"])
        rect_distance=np.linalg.norm(np.maximum(np.abs(actor_locations[:,None,:]-rects[None,:,:2])
                                                 -rects[None,:,2:],0),axis=2)
        circle_distance=np.linalg.norm(actor_locations[:,None,:]-circles[None,:,:2],axis=2)-circles[None,:,2]
        actor_static=float(min(rect_distance.min(),circle_distance.min())-actor["radius_m"]-.0025)
        assert static>=.22 and actor_static>=.15
        candidates=[]
        for phase in (0.,math.pi/2,math.pi,3*math.pi/2):
            direct,_=circle_clearance(t,pose,actor,phase)
            if direct.min()>=.15:
                continue
            for wait in (5.,10.,15.,20.,25.,30.,35.,40.,45.,50.,55.,60.):
                minima=[]
                for shift in (-.5,0.,.5):
                    delay=wait+shift
                    move,actor_dist=circle_clearance(t+delay,pose,actor,phase)
                    wait_times=np.linspace(0,delay,math.ceil(delay/.05)+1)
                    holding,_=circle_clearance(wait_times,np.repeat(pose[:1,:],len(wait_times),axis=0),actor,phase)
                    end_times=np.linspace(delay+t[-1],delay+t[-1]+22.,441)
                    parked,_=circle_clearance(end_times,np.repeat(pose[-1:,:],len(end_times),axis=0),actor,phase)
                    minima.append(float(min(move.min()-.0021,holding.min()-.0021,parked.min()-.0021,static)))
                robust=min(minima)-actor["omega_rad_s"]*actor["amplitude_m"]*.25
                if robust<.18:
                    continue
                candidates.append({"phase_rad":phase,"uninterrupted_sample_minimum_m":float(direct.min()),
                                   "witness_wait_s":wait,"geometry_lower_m_with_half_s_wait_uncertainty":robust})
                break
        cases.append({"id":name,"vehicle_start_xy":start,"vehicle_goal_xy":goal,
                      "actor_static_clearance_lower_m":actor_static,"road_static_lower_m":static,
                      "actor":actor,"geometrically_admitted_timing_pairs":candidates})
    proof={"physics_steps":0,"causal_policy_qualified":False,"moving_actor_fixture_built":False,
           "offline_oracle_only":True,"cases":cases}
    with (OUT/"VISIBLE_CROSSING.json").open("x") as f:
        json.dump(proof,f,indent=2,allow_nan=False)
    print(json.dumps(proof))


if __name__=="__main__":
    main()
