"""Optimize the approach, a through motion and a return to the route. No plant access."""
import math
import numpy as np
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[2]/'runs/v3037_paper_input_comparisons/python'))
from scipy.optimize import least_squares
from experiments.v2939_forecast_proposal import native_v2 as native
from experiments.v2870_confirmation_g2_dynamic_inputs.public_support import FAMILIES,public_support
from experiments.v2939_forecast_proposal.readback import static_distance,box_distance
from concurrent.futures import ThreadPoolExecutor
import os
F=.24353421020226934
LIM=math.atan(.6/1.32)

def profiles(x,legs):
    return [(n//4 if j<3 else n-3*(n//4),x[5*i]*.1,x[5*i+j+1]) for i,n in enumerate(legs) for j in range(4)]
def tape(x,legs):
    return np.vstack([np.tile([v,v*u/1.32],(n,1)) for n,v,u in profiles(x,legs)])
def roll(model,lib,x,legs):
    q,m=model[:2];chunks=[]
    for n,v,u in profiles(x,legs):
        st,ctrl,mem=native.expand(lib,q,m,[math.atan(.6*u/1.32)],[v],n,*model[2:])
        chunks.append(st[0]);q,m=st[0,-1],mem[0]
    return np.vstack(chunks)
def brief(s):return [round(float(v),5) for v in s[:3]]
def make(req,bounds,model,opt,*,terminal=False):
    low,high=bounds
    family=req['family']; a=FAMILIES[family].moving_axis
    b=1-a
    q=model[0]; yaw=req['route']['goal_yaw']; goal=np.array(req['route']['goal_xy'])
    fwd=np.array([math.cos(yaw),math.sin(yaw)]); lat=np.array([-fwd[1],fwd[0]])
    station=(low[0,b]+high[0,b])/2
    dist=(station-q[b])*fwd[b]; end=(goal-q[:2])@fwd
    # Clock and passing side are candidates. The selected side depends on causal clearance.
    side=(-1 if opt%2==0 else 1)
    extra=opt>=8
    if extra:
        intent=req['intents'][opt-8]
        u,v,phase=intent['turn'],intent['pace'],intent['phase']
        side=float(np.sign(u*lat[a]))
        if terminal:
            if end<=.80:legs=[400 if phase<.5 else 800,800]
            elif end<=2.04:legs=[800 if phase<.5 else 1600,1600]
            else:legs=[1600 if phase<.5 else 2100,2100]
        else:
            first=(800,1600,2100)[min(2,int(phase*3))]
            legs=[first,2100,1600,1600]
    elif terminal:
        length=(800 if end<.81 else 1600 if end<1.53 else 2100)
        legs=[length] if end<=2.04 else [2100,1600]
        if opt>=4 and len(legs)==1:legs=[2100]
    else:
        first=(800,1600,2100,2100)[opt//2]
        legs=[first,2100,1600]
    lengths=np.array(legs)*.001; stops=np.cumsum(legs)
    firstd=np.clip(dist-(1.06 if opt<6 else 1.22),.28,lengths[0]*.98)
    target=goal.copy()
    if not terminal and end>4.25:target-=fwd*(end-4.15)
    if terminal and end>3.5:target-=fwd*(end-3.42)
    if terminal:
        speeds=np.clip(np.full(len(legs),max(.2,end-.05)/lengths.sum()),.15,.985)
    else:
        speeds=np.array([firstd/lengths[0],.98,np.clip((min(end,4.15)-firstd-2.03)/1.6,.25,.95)])
    if extra and not terminal:
        speeds=np.array([firstd/lengths[0],.98,.72,.62])
    initial=np.zeros((len(legs),5))
    initial[:,0]=speeds
    if not terminal:
        s=side*lat[a]
        initial[:3,1:]=s*np.array([[.78,.76,.46,-.25],[-.70,-.72,-.4,-.20],[.55,.42,.0,.0]])
    else:
        initial[:,1:]=side*(.15 if opt<4 else .45)*np.array([1,1,-1,-1])
        if opt in (2,3,6,7):
            initial[0,1:]=side*np.array([-.4,.85,.85,.42])
            if len(legs)>1:initial[1,1:]=side*np.array([.65,.48,-.78,-.8])
    if extra:
        initial[0,0]=np.clip(.5*(initial[0,0]+v),.1,.999)
        initial[0,1:]=u*np.array([1.,.85,.30,-.4])
        if terminal:
            initial[1,1:]=u*np.array([-.65,-.5,-.15,.25])
        else:
            initial[1:,1:]=u*np.array([[.45,.25,-.55,-.92],[-.95,-.85,-.35,.2],[.48,.65,.5,.1]])
    x=initial.ravel()
    lo=np.tile([.1,-.999,-.999,-.999,-.999],len(legs));hi=np.tile([1.,.999,.999,.999,.999],len(legs))
    known=req['public']['known'];rect=np.array(known['known_rectangles'])
    keep=np.linalg.norm(np.maximum(0,np.abs(rect[:,:2]-q[:2])-rect[:,2:]),axis=1)<sum(lengths)+1.25
    rect=rect[keep]
    prior=public_support(family)
    def box(n):
        pad=max(0,n+1-len(low))
        return [np.vstack([arr,np.tile(prior[k],(pad,1))]) for arr,k in zip(bounds,['center_lo_xy','center_hi_xy'])]
    # Lookahead beyond the 43 s forecast reverts to the full family support.
    lo_box,hi_box=box(int(stops[-1]+2200))
    ticks=np.unique(np.r_[np.arange(25,stops[-1]+1,25),stops])
    tail_ticks=np.hstack([k+np.arange(0,2201,100) for k in stops])
    clock=np.r_[ticks,tail_ticks]
    ai=(hi_box[clock]+lo_box[clock])/2; ar=(hi_box[clock]-lo_box[clock])/2
    lib=native.library()
    def sep(c,s,poses,mid,rad):
        dx,dy=(mid-poses[...,:2]).T if poses.ndim==2 else np.moveaxis(mid-poses[...,:2],-1,0)
        ax,ay=np.moveaxis(rad,-1,0);ac,ss=abs(c),abs(s)
        return np.maximum.reduce([abs(dx)-ax-.44*ac-.375*ss,abs(dy)-ay-.44*ss-.375*ac,
          abs(dx*c+dy*s)-.44-ax*ac-ay*ss,abs(dy*c-dx*s)-.375-ax*ss-ay*ac])
    def evaluate(z,exact,record=False):
        if exact:
            trace=roll(model,lib,z,legs)
            path=trace[ticks-1,:3];finish=trace[stops-1,:3]
        else:
            par=np.array(profiles(z,legs));k=np.searchsorted(np.cumsum(par[:,0]),ticks)
            d=np.diff(np.r_[0,ticks])*.01*par[k,1];da=d*par[k,2]/1.32
            angle=q[2]+np.cumsum(da)
            base=q[:2]-.30*np.array([math.cos(q[2]),math.sin(q[2])])
            rear=base+np.cumsum(d[:,None]*np.stack([np.cos(angle-.5*da),np.sin(angle-.5*da)],axis=1),axis=0)
            path=np.c_[rear+.30*np.c_[np.cos(angle),np.sin(angle)],angle]
            finish=path[np.searchsorted(ticks,stops)]
        poses=np.vstack([path,np.repeat(finish,23,axis=0)])
        c=np.cos(poses[:,2]);s=np.sin(poses[:,2])
        sta=sep(c[:,None],s[:,None],poses[:,None,:],rect[:,:2],rect[:,2:]).min(axis=1)-F-.002
        dyn=sep(c,s,poses,ai,ar)-F-.142
        last=finish[-1]
        endpoint=np.r_[last[:2]-target,math.remainder(last[2]-yaw,math.tau)]
        if record:
            gaps=np.minimum(sta,dyn)
            return dict(ends=[brief(r) for r in finish],static=float(sta.min()),dynamic=float(dyn.min()),
                error=endpoint.tolist(),max_speed=np.abs(trace[:,3:6]).max(axis=0).tolist(),
                approach_margin=float(gaps[np.r_[np.flatnonzero(ticks<=stops[0]),len(ticks)+np.arange(23)]].min()))
        angles=z.reshape(-1,5)[:,1:].ravel()
        if extra:
            # Leave room inside the position tolerance to align with the goal.
            residual=endpoint.copy(); mag=np.linalg.norm(residual[:2])
            residual[:2]*=max(.15,1.-.23/max(mag,1e-9))
            residual[2]*=2.
        else:residual=endpoint
        cost=[residual*np.array([2.,2.,2.5]),.035*np.diff(angles),.012*angles,
              np.minimum(sta-.027,0)*8,np.minimum(dyn-.033,0)*8]
        if extra:
            cost.extend([np.array([.14*(z[0]-v),.10*(z[1]-u)]),.04*np.diff(z[::5])])
        if not terminal:
            firstpos=(finish[0,:2]-q[:2])@fwd
            secondpos=(finish[1,:2]-q[:2])@fwd
            # A braking position must be available on each side, even if the nominal motion continues.
            cost.extend([np.array([.35*(firstpos-(dist-1.03)),min(secondpos-dist-.94,0)*2.5,
                     (z[5]-1)*.40]),.9*np.minimum(side*(path[:,a]-goal[a])-.38,0)*
                         np.exp(-((path[:,b]-station)/.42)**2)])
        return np.concatenate(cost)
    for exact,limit in [(False,24),(True,15)]:
        def fun(z):return evaluate(z,exact)
        def jac(z):
            r=fun(z);h=.005 if exact else .00015
            e=np.eye(len(z))*np.where(z+h<=hi,h,-h)
            return np.column_stack([(fun(z+d)-r)/d[j] for j,d in enumerate(e)])
        res=least_squares(fun,x,jac=jac,bounds=(lo,hi),max_nfev=limit,ftol=1e-5,xtol=.0001)
        x=res.x
    info=evaluate(x,True,True)
    return dict(index=opt,intent=intent if extra else None,legs=legs,x=x.tolist(),cost=float(res.cost),**info)
def rank(r):
    v=r['max_speed']
    return (r['approach_margin']<.008,min(r['static'],r['dynamic'])<0,
             max(v[0]-.13,v[1]-.03,v[2]-.16)>.000001,r['cost'],r['index'])
def search(req,bounds,ctx,terminal=False):
    model=native.inputs(ctx[2],req)
    def solve(i):
        core=int(os.environ['PHASE_ARM_CPU']);assert core in (*range(8),*range(16,24));os.sched_setaffinity(0,{core});assert os.sched_getscheduler(0)==os.SCHED_IDLE
        return make(req,bounds,model,i,terminal=terminal)
    with ThreadPoolExecutor(1) as pool:rows=list(pool.map(solve,range(12)))
    return sorted(rows,key=rank)
