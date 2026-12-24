"""Direct shooting in speed and curvature, with no crossing waypoint or exit heuristic."""
import math
import os
import time
import numpy as np
from offset_solver import profiles, roll, tape, native, least_squares
from experiments.v2870_confirmation_g2_dynamic_inputs.public_support import public_support
from experiments.v2855_confirmation_offline_runtime_adapters.budget import PREDICTION_FLOOR_M as FLOOR


def horizon(index, end, intents, terminal):
    """Same duration catalogue as the registered multi-leg arm, independent controls."""
    if index < 8:
        if not terminal:
            return [(800,1600,2100,2100)[index//2],2100,1600]
        if end>2.04:return [2100,1600]
        return [2100 if index>=4 or end>=1.53 else (800 if end<.81 else 1600)]
    phase=intents[index-8]['phase']
    if not terminal:return [(800,1600,2100)[min(2,int(phase*3))],2100,1600,1600]
    short,long=(400,800) if end<=.80 else ((800,1600) if end<=2.04 else (1600,2100))
    return [short if phase<.5 else long,long]


def radical(k,base):
    result=0.
    scale=1.
    while k>0:
        k,j=divmod(k,base)
        scale/=base
        result+=j*scale
    return result


def start(index,legs,distance,terminal):
    k=index//2+1
    side=(-1,1)[index%2]
    z=np.zeros((len(legs),5))
    nominal=np.clip(distance/(sum(legs)*.001),.15,.985)
    # Sample the first speed separately from subsequent cruise speeds.
    z[:,0]=np.clip(nominal+np.array([.2*(radical(k+j,5)-.5) for j in range(len(legs))]),.12,.99)
    if not terminal:z[0,0]=.3+.69*radical(k,2)
    times=np.repeat(np.asarray(legs,float)/4,4)
    phase=(np.cumsum(times)-times/2)/sum(legs)
    amp=.25+.74*radical(k,3)
    wave=np.cos(math.tau*phase) if len(legs)>1 else np.cos(math.pi*phase)
    z[:,1:]=(side*amp*wave).reshape(-1,4)
    return z.ravel()


def separation(dx,dy,c,s,rx,ry):
    """Conservative rectangular separation along the four edge normals."""
    ac,ss=np.abs(c),np.abs(s)
    return np.maximum.reduce((np.abs(dx)-rx-.44*ac-.375*ss,np.abs(dy)-ry-.44*ss-.375*ac,
        abs(dx*c+dy*s)-.44-rx*ac-ry*ss,abs(dy*c-dx*s)-.375-rx*ss-ry*ac))


def solve(req,bounds,model,lib,index,terminal):
    q=model[0]
    yaw=req['route']['goal_yaw']
    goal=np.array(req['route']['goal_xy'])
    e=(goal-q[:2])@np.array([math.cos(yaw),math.sin(yaw)])
    legs=horizon(index,e,req['intents'],terminal)
    steps=np.cumsum(legs)
    seed=start(index,legs,float(np.linalg.norm(goal-q[:2])),terminal)
    lower=np.tile([.05]+[-.999]*4,len(legs))
    upper=np.tile([1.]+[.999]*4,len(legs))
    ticks=np.unique(np.r_[np.arange(25,steps[-1]+1,25),steps])
    end_idx=np.searchsorted(ticks,steps)
    exposure=(steps[:,None]+np.arange(0,2201,100)).ravel()
    ids=np.r_[ticks,exposure]
    support=public_support(req['family'])
    def sample(box,prior):
        return np.where((ids<len(box))[:,None],box[np.minimum(ids,len(box)-1)],np.asarray(prior))
    lo=sample(bounds[0],support['center_lo_xy'])
    hi=sample(bounds[1],support['center_hi_xy'])
    centre=(lo+hi)*.5
    half=(hi-lo)*.5
    known=req['public']['known']
    rect=np.asarray(known['known_rectangles'],float).reshape(-1,4)
    circ=np.asarray(known['known_circles'],float).reshape(-1,3)
    reach=steps[-1]*.001+1.25
    rect=rect[np.linalg.norm(np.maximum(0,abs(rect[:,:2]-q[:2])-rect[:,2:]),axis=1)<=reach]
    circ=circ[np.linalg.norm(circ[:,:2]-q[:2],axis=1)<=reach+circ[:,2]]
    # Quarter-leg boundaries coincide with the 0.25 s quadrature grid.
    duration=np.repeat(np.asarray(legs)//4,4)
    assert all(v%100==0 for v in legs)
    bins=np.searchsorted(np.cumsum(duration),ticks)
    dt=np.diff(np.r_[0,ticks])*.01
    rear=q[:2]-.30*np.array([math.cos(q[2]),math.sin(q[2])])
    tally=[0,0]
    def objective(z,exact,extract=False):
        tally[int(exact)]+=1
        control=z.reshape(-1,5)
        steer=control[:,1:].ravel()
        if exact:
            trace=roll(model,lib,z,legs)
            path=trace[ticks-1,:3]
        else:
            ds=dt*.1*control[bins//4,0]
            turn=ds*steer[bins]/1.32
            psi=q[2]+np.cumsum(turn)
            mid=psi-turn*.5
            axle=rear+np.cumsum(np.column_stack([ds*np.cos(mid),ds*np.sin(mid)]),axis=0)
            path=np.column_stack([axle[:,0]+.30*np.cos(psi),axle[:,1]+.30*np.sin(psi),psi])
        stops=path[end_idx]
        poses=np.vstack((path,np.repeat(stops,23,axis=0)))
        x,y,theta=poses.T
        c,s=np.cos(theta),np.sin(theta)
        wall=np.minimum(5-abs(x)-.44*abs(c)-.375*abs(s),5-abs(y)-.44*abs(s)-.375*abs(c))
        if len(rect):
            dx,dy=rect[:,0]-x[:,None],rect[:,1]-y[:,None]
            wall=np.minimum(wall,separation(dx,dy,c[:,None],s[:,None],rect[:,2],rect[:,3]).min(axis=1))
        if len(circ):
            dx,dy=circ[:,0]-x[:,None],circ[:,1]-y[:,None]
            along=abs(dx*c[:,None]+dy*s[:,None])-.44
            across=abs(dy*c[:,None]-dx*s[:,None])-.375
            point=np.hypot(np.maximum(along,0),np.maximum(across,0))+np.minimum(0,np.maximum(along,across))
            wall=np.minimum(wall,(point-circ[:,2]).min(axis=1))
        static=wall-FLOOR-.002
        moving=separation(centre[:,0]-x,centre[:,1]-y,c,s,half[:,0],half[:,1])-FLOOR-.142
        err=np.r_[path[-1,:2]-goal,math.remainder(path[-1,2]-yaw,math.tau)]
        if extract:
            gap=np.minimum(static,moving)
            return dict(ends=stops.tolist(),error=err.tolist(),static=float(static.min()),dynamic=float(moving.min()),
                        first=float(min(gap[:end_idx[0]+1].min(),gap[len(ticks):len(ticks)+23].min())),
                        max_speed=np.max(abs(trace[:,3:6]),axis=0).tolist())
        return np.concatenate([err*np.array([2.,2.,2.5]),.035*np.diff(steer),.012*steer,
             .04*np.diff(control[:,0]),8*np.minimum(0,static-.027),8*np.minimum(0,moving-.033)])
    z=seed
    work=[]
    for exact,limit,h in [(False,24,.00015),(True,15,.005)]:
        def fun(v):return objective(v,exact)
        def jac(v):
            base=fun(v)
            changes=np.diag(np.where(v+h<=upper,h,-h))
            return np.column_stack([(fun(v+dv)-base)/dv[j] for j,dv in enumerate(changes)])
        res=least_squares(fun,z,jac=jac,bounds=(lower,upper),max_nfev=limit,ftol=1e-5,xtol=.0001)
        z=res.x
        work.append(int(res.nfev))
    details=objective(z,True,True)
    return dict(index=index,x=z.tolist(),legs=legs,cost=float(res.cost),primary_calls=work,
                all_calls=tally,dynamics_steps=int(tally[1]*sum(legs)),**details)


def rank(row):
    miss=math.hypot(*row['error'][:2])
    angle=abs(row['error'][2])
    return (row['first']<0,min(row['static'],row['dynamic'])<0,
            miss>.45 or angle>.15,row['cost'],row['index'])


def search(req,bounds,ctx,terminal):
    assert os.sched_getaffinity(0)=={int(os.environ['PHASE_ARM_CPU'])}
    assert os.sched_getscheduler(0)==os.SCHED_IDLE
    begin=time.monotonic()
    lib=native.library()
    model=native.inputs(ctx[2],req)
    results=[solve(req,bounds,model,lib,j,terminal) for j in range(12)]
    return sorted(results,key=rank),time.monotonic()-begin
