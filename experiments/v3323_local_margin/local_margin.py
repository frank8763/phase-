"""Time-matched lateral envelope, terminal heading correction, and alternative clocks."""
import math
import numpy as np
from tracking_reserve_v3320 import reserve

def tracking(cmd,proof,poses,runner,policy,public,arm):
    base=reserve(cmd,proof['static_lower_m'])
    base['whole_veto']=base['refresh']
    if arm=='no_track' or not base['refresh'] or not proof['admitted']:
        return base
    # Retain the full end-of-motion allowance throughout the brake. Apply it
    # on both sides of the local body normal and assess the actual footprint.
    n=len(cmd)
    travel=np.cumsum(np.abs(cmd[:,0]))*.01
    turn=np.cumsum(np.abs(cmd[:,1]))*.01
    width=.5*travel*math.sin(.15)*np.minimum(1.,turn)
    width=np.r_[0.,width,np.full(len(poses)-1-n,width[-1])]
    normal=np.column_stack((-np.sin(poses[:,2]),np.cos(poses[:,2])))
    fp=policy.Gate(public).footprint
    variants=[]
    for sign in (-1.,1.):
        path=poses.copy()
        path[:,:2]+=sign*width[:,None]*normal
        gap=policy.pose_values(fp,path)-runner.committed.shared.GEOMETRY_PADDING
        j=int(gap.argmin())
        variants.append([float(gap[j]),j,int(sign),float(width[j])])
    critical=min(variants)
    base.update(side_min=critical[0],at=critical[1],side=critical[2],local_width=critical[3],
                refresh=bool(critical[0]<.15))
    return base

def error(pose,goal,yaw):
    return math.dist(pose[:2],goal),math.remainder(pose[2]-yaw,math.tau)

def align(cmd,angle):
    length=.01*float(cmd[:,0].sum())
    if length<.005:return
    for gain in (1.,1.5,.5):
        q=cmd.copy()
        limit=q[:,0]/1.32
        q[:,1]=np.clip(q[:,1]-gain*angle*q[:,0]/length,-limit,limit)
        yield q

def clocks(cmd):
    # Change traversal time without changing commanded curvature.
    for factor in (1.25,.75,.50):
        q=cmd.copy()
        v=np.clip(q[:,0]*factor,.005,.10)
        q[:,1]*=v/q[:,0]
        q[:,0]=v
        if not np.allclose(q,cmd,atol=1e-12,rtol=0):yield factor,q

def final_score(dist,angle):
    return max(dist/.45,abs(angle)/.15),abs(angle)/.15+dist/.45
