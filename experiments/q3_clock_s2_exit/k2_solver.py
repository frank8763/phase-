"""Q3 transit windows: RP-CCR lateral anchors, braking stations and exit steering.
Uses the shared dynamics and the wall/circle residuals of the direct shooting control.
A predicted suffix is a ranking hint only. Every motion must still be certified."""
import math,hashlib
import os
import time
import numpy as np
from offset_solver import profiles, roll, tape, native, least_squares
from experiments.v2870_confirmation_g2_dynamic_inputs.public_support import public_support
from experiments.v2855_confirmation_offline_runtime_adapters.budget import PREDICTION_FLOOR_M as FLOOR


from experiments.v2870_confirmation_g2_dynamic_inputs.public_support import FAMILIES
from shooting import horizon, start

def timing_guide(req,bounds):
    # Fit only the ordered, measured interval history to the middle of the public
    # frequency band. Used for preference, never for the verification envelope.
    spec=FAMILIES[req['family']];a=spec.moving_axis
    centre=np.mean(np.asarray(spec.moving_anchor,float))
    w=.5*sum(public_support(req['family'])['periodic_omega_bounds_rad_s'])
    clock=req['origin']['sim_time']
    obs=np.asarray(req['window']['observations'],float).reshape(-1,3)
    idx=np.arange(4301)*.01
    prior=(bounds[0][:,a]+bounds[1][:,a])*.5
    if len(obs)<4:return centre,prior
    t,lo,hi=obs.T
    assert t[-1]<=clock+1e-7 and np.all(np.diff(t)>0) and (lo<=hi).all()
    age=t-clock
    phi=np.c_[np.ones(len(t)),np.cos(w*age),np.sin(w*age)]
    weight=1/(.045+hi-lo)
    lhs=phi*weight[:,None];rhs=((lo+hi)*.5-centre)*weight
    reg=np.diag([100.,.8,.8])
    z=np.linalg.solve(lhs.T@lhs+reg,lhs.T@rhs)
    base=centre+np.clip(z[0],float(spec.moving_anchor[0])-centre,float(spec.moving_anchor[1])-centre)
    z[1:]*=min(1.,.70/max(1e-6,np.linalg.norm(z[1:])))
    fitted=base+z[1]*np.cos(w*idx)+z[2]*np.sin(w*idx)
    return base,np.clip(fitted,bounds[0][:,a],bounds[1][:,a])

def placement(req,bounds,q,yaw,goal,index,e,terminal):
    a=FAMILIES[req['family']].moving_axis
    forward=np.array([math.cos(yaw),math.sin(yaw)])
    b=1-a
    station=((bounds[0][0,b]+bounds[1][0,b])*.5-q[b])*forward[b]
    side=(-1.,1.)[index%2]
    turn=side*forward[b]*(1. if a==1 else -1.)
    base,guide=req['guide']
    if station<.49:
        legs=horizon(index,e,req['intents'],True)
        seed=start(index,legs,float(np.linalg.norm(goal-q[:2])),True).reshape(-1,5)
        if index<4:
            seed[:,1:]=turn*np.array([.52,.46,-.5,-.49])*(1 if index<2 else .35)
        return a,b,forward,station,'exit',0.,legs,seed.ravel()
    if station>1.26:
        n=(800,1600,2100,800,1600,2100)[index//2]
        legs=[n,2100,1600]
        stage=True
    else:
        legs=[2100,1600]
        stage=False
    n=legs[0] if stage else 0
    mid=n+round(1000*(1.05 if stage else station))
    delta=side*(guide[mid]-base)
    lateral=np.clip(.86+delta,.345,.54)
    if index>=6:lateral=min(.56,lateral+.058)
    # The second half of the entry bank targets a later opening, not the
    # immediate crossing. Identical seeds and suffix model on both arms.
    if stage and index>=6:lateral=.49
    lane=base+side*lateral
    seed=np.zeros((len(legs),5))
    if stage:
        seed[0,0]=np.clip((station-1.067)/(.001*n),.12,.995)
        seed[0,1:]=turn*np.array([.89,.73,.18,-.47])
    j=int(stage)
    seed[j,0]=.999
    if stage:seed[j,1:]=turn*np.array([-.25,-.60,-.45,.46])
    else:
        shapes=[[.1,-.74,-.53,.54],[.75,-.74,-.94,.32],[-.55,-.42,-.41,.41],
                [1.,-.18,-.99,-.20],[.1,-.3,-.65,.05],[-.9,.51,-.71,.42]]
        seed[j,1:]=turn*np.array(shapes[index//2])
    seed[-1,0]=np.clip((e-station-1.00)/1.6,.15,.99)
    seed[-1,1:]=turn*np.array([-.35,.20,.60,.35])
    if stage and index>=6:
        seed[0,1:]=turn*np.array([.53,.97,.39,-.79])
        seed[1,1:]=turn*np.array([-.40,-.82,-.23,.76])
    return a,b,forward,station,'stage' if stage else 'cross',lane,legs,seed.ravel()

def box_gap(dx,dy,c,s,rx,ry):
    # Lower bound from the four axes plus two Euclidean distances to enclosing
    # axis-aligned rectangles. At a corner this reduces artificial rejection.
    along=abs(dx*c+dy*s)-.44-rx*abs(c)-ry*abs(s)
    across=abs(dy*c-dx*s)-.375-rx*abs(s)-ry*abs(c)
    ex=abs(dx)-rx-.44*abs(c)-.375*abs(s)
    ey=abs(dy)-ry-.44*abs(s)-.375*abs(c)
    def signed(x,y):
        return np.hypot(np.maximum(x,0),np.maximum(y,0))+np.minimum(0,np.maximum(x,y))
    return np.maximum(signed(ex,ey),signed(along,across))

def solve(req,bounds,model,lib,index,terminal):
    q=model[0]
    yaw=req['route']['goal_yaw']
    goal=np.array(req['route']['goal_xy'])
    e=(goal-q[:2])@np.array([math.cos(yaw),math.sin(yaw)])
    a,b,fwd,station,mode,lane,legs,seed=placement(req,bounds,q,yaw,goal,index,e,terminal)
    residual_on=req['residual_on']
    # Both arms use these same initial controls, durations, common state and constraints.
    base,guide=req['guide']
    side=(-1.,1.)[index%2]
    sign=side*fwd[b]*(1 if a==1 else -1)
    mid=(legs[0] if mode=='stage' else 0)+round(1000*(1.045 if mode=='stage' else max(0,station)))
    opportunity=-side*(guide[min(4300,mid)]-base)
    # A high peak at the crossing centre can be gone by the time the rear
    # clears. Develop lateral room and steering angle before the crossing.
    urgency=float(np.clip((opportunity-.41)/.15,0.,1.)) if mode=='stage' else 0.
    lateral=base+side*((.305 if index<6 else .352)+.028*urgency)
    approach_yaw=.220+.035*urgency
    before_target=(1.065 if index<6 else 1.085)
    preferred=.53*(q[a]-base)+.47*(goal[a]-base)
    # Signed steering and lateral progress attainable on the chosen side.
    alignment=side*preferred
    steps=np.cumsum(legs)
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
    model_centre=centre.copy();model_half=half.copy()
    if mode=='stage':
        # Only the hypothetical suffix uses a point fit. Index construction keeps
        # every first-leg and first-brake sample unchanged. Full-rate external
        # certification always uses the original bounds for every action.
        mask=np.r_[ticks>steps[0],np.repeat(np.arange(len(steps))>0,23)]
        mask &= ids<=4300
        model_centre[mask,a]=guide[ids[mask]]
        model_half[mask,a]=np.minimum(.035,half[mask,a])
        if index>=6:
            # Optimistic geometry for a future opposite peak. It is strictly
            # a suffix cost, never part of a certificate or executable tape.
            # A first-leg brake remains against the original enclosure.
            suffix=np.r_[ticks>steps[0],np.repeat(np.arange(len(steps))>0,23)]
            phase=.065*.01*(ids[suffix]-steps[0]-1050)
            model_centre[suffix,a]=base-side*.56*np.cos(phase)
            model_half[suffix,a]=.045
    if mode=='cross':
        # Cost on a union of three release-time slices of the same causal
        # envelope. Each actual check still uses the original full-rate box.
        mask=np.r_[ticks<=steps[0],np.repeat(np.arange(len(steps))==0,23)]
        mask &= ids+55<len(bounds[0])
        i=ids[mask]
        left=np.maximum(0,i-55)
        low=np.minimum.reduce([bounds[0][k,a] for k in (left,i,i+55)])
        high=np.maximum.reduce([bounds[1][k,a] for k in (left,i,i+55)])
        model_centre[mask,a]=(high+low)*.5
        model_half[mask,a]=(high-low)*.5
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
    target=goal.copy()
    if mode!='exit':
        target-=fwd*max(0.,e-station-2.46)
    elif e>3.40:target-=fwd*(e-3.36)
    elif e>2.04 and len(legs)==1:target-=fwd*(e-1.96)
    final=bool(np.linalg.norm(target-goal)<.01)
    is_stage=mode=='stage'
    cross=int(is_stage)
    near=goal[a]
    def angle(z):return math.remainder(float(z)-yaw,math.tau)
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
            wall=np.minimum(wall,box_gap(dx,dy,c[:,None],s[:,None],rect[:,2],rect[:,3]).min(axis=1))
        if len(circ):
            dx,dy=circ[:,0]-x[:,None],circ[:,1]-y[:,None]
            along=abs(dx*c[:,None]+dy*s[:,None])-.44
            across=abs(dy*c[:,None]-dx*s[:,None])-.375
            point=np.hypot(np.maximum(along,0),np.maximum(across,0))+np.minimum(0,np.maximum(along,across))
            wall=np.minimum(wall,(point-circ[:,2]).min(axis=1))
        static=wall-FLOOR-.002
        moving=box_gap(model_centre[:,0]-x,model_centre[:,1]-y,c,s,model_half[:,0],model_half[:,1])-FLOOR-.142
        err=np.r_[path[-1,:2]-target,angle(path[-1,2])]
        if extract:
            gap=np.minimum(static,moving)
            first=float(min(gap[:end_idx[0]+1].min(),gap[len(ticks):len(ticks)+23].min()))
            pos=(stops[:,:2]-q[:2])@fwd
            return dict(ends=stops.tolist(),error=err.tolist(),static=float(static.min()),dynamic=float(moving.min()),
                    first=first,approach_margin=first,mode=mode,station=float(station),target_final=final,
                    opportunity=float(opportunity),entry_yaw=angle(stops[0,2]),lateral_error=float(stops[0,a]-lateral),
                    fit_centre=float(base),lane=float(lane),stage_hint=bool(is_stage),
                    side_alignment=float(alignment),ready=float(side*(stops[0,a]-base)+.62*sign*math.sin(angle(stops[0,2]))),
                    late_opening=bool(mode=='stage' and index>=6),
                    rear=float(pos[cross]-station-.44*abs(math.cos(angle(stops[cross,2])))-.375*abs(math.sin(angle(stops[cross,2])))-FLOOR-.142),
                    remain=float(station-pos[0]),exit_depth=float(pos[cross]-station),
                    outlet_offset=float(stops[cross,a]-near),outlet_yaw=angle(stops[cross,2]),
                    max_speed=np.max(abs(trace[:,3:6]),axis=0).tolist())
        residual=err.copy()
        if final:
            residual[:2]*=max(.23,1.-.20/max(1e-8,np.linalg.norm(err[:2])))
        terms=[residual*np.array([2.9,2.9,5.1]),.065*np.diff(steer),.022*steer,
               .035*np.diff(control[:,0]),9*np.minimum(0,static-(.080 if mode!='exit' else .055)),9*np.minimum(0,moving-(.036 if mode!='exit' else .025))]
        if residual_on and mode!='exit':
            line=(path[:,:2]-q[:2])@fwd-station
            thru=stops[cross]
            depth=(thru[:2]-q[:2])@fwd-station
            # Keep body and brake tail clear at hand-off, then return toward the goal.
            outlet=angle(thru[2])
            tail=depth-.44*abs(math.cos(outlet))-.375*abs(math.sin(outlet))-FLOOR-.142
            terms.extend([np.array([6.0*min(depth-.970,0),2.2*(control[cross,0]-.998),
                      1.35*(thru[a]-near),1.30*outlet,9.0*min(tail-.045,0),
                      4.*max(0,abs(thru[a]-near)-.58)]),
                      .78*(path[:,a]-lane)*np.exp(-(line/.57)**2),
                      .45*np.sin(path[:,2]-yaw)*np.exp(-(line/.71)**2)])
            if is_stage:
                before=station-(stops[0,:2]-q[:2])@fwd
                terms.append(np.array([9.0*(before-before_target),14.*min(before-1.038,0.),
                    4.2*(angle(stops[0,2])-sign*approach_yaw),5.7*(stops[0,a]-lateral),
                    6.*min(0.,side*(stops[0,a]-base)+.62*sign*math.sin(angle(stops[0,2]))-.450)]))
        return np.concatenate(terms)
    z=np.clip(seed,lower,upper)
    init_key=hashlib.sha256(np.ascontiguousarray(np.r_[legs,z],dtype='<f8').tobytes()).hexdigest()
    work=[]
    for exact,limit,h in [(False,14,.00015),(True,6,.005)]:
        def fun(v):return objective(v,exact)
        def jac(v):
            base=fun(v)
            changes=np.diag(np.where(v+h<=upper,h,-h))
            return np.column_stack([(fun(v+dv)-base)/dv[j] for j,dv in enumerate(changes)])
        res=least_squares(fun,z,jac=jac,bounds=(lower,upper),max_nfev=limit,ftol=1e-5,xtol=.0001)
        z=res.x
        work.append(int(res.nfev))
    details=objective(z,True,True)
    return dict(index=index,x=z.tolist(),legs=legs,cost=float(res.cost),primary_calls=work,init_key=init_key,
                all_calls=tally,dynamics_steps=int(tally[1]*sum(legs)),**details)


def rank(row):
    mode=row['mode']
    gap=min(row['static'],row['dynamic'])
    err=row['error']
    pose=math.hypot(*err[:2])+1.6*abs(err[2])
    if mode=='exit':
        return (row['first']<.012,gap<0,pose+.015*row['cost'],row['index'])
    if mode=='stage':
        risky=not 1.005<=row['remain']<=1.163 or abs(row['entry_yaw'])>.40
        # A strong current opening is secondary to starting on the reachable
        # side and keeping room to make another certified short move.
        loss=(5.2*abs(row['remain']-1.066)+2.*abs(row['lateral_error'])
              +3.5*max(.45-row['ready'],0.)+1.3*max(0.,row['ready']-.56)
              -.62*row['opportunity']-4.2*row['side_alignment']
              +2.8*max(0,-row['static'])+1.3*max(0,-row['dynamic'])+.20*pose+.002*row['cost'])
        # At a far station, prefer the already-distinct 2100-tick initial
        # leg. Keeping the original leg bank preserves the 12 unique init keys.
        long_first = 0 if (row['station']<=2.20 or row['legs'][0]==2100) else 1
        return (row['first']<.035,risky,long_first,loss,row['index'])
    illegal=row['rear']<.004 or abs(row['outlet_offset'])>.775 or abs(row['outlet_yaw'])>.43
    loss=pose+.65*abs(row['outlet_offset'])+.5*abs(row['outlet_yaw'])+.006*row['cost']
    return (row['first']<-.021,illegal,gap<-.025,loss-2.8*min(.08,gap),row['index'])


def direct_rank(row):
    miss=math.hypot(*row['error'][:2])
    angle=abs(row['error'][2])
    return (row['first']<0,min(row['static'],row['dynamic'])<0,miss>.45 or angle>.15,row['cost'],row['index'])

def search(req,bounds,ctx,terminal,lead):
    assert os.sched_getaffinity(0)=={int(os.environ['PHASE_ARM_CPU'])}
    assert os.sched_getscheduler(0)==os.SCHED_IDLE
    begin=time.monotonic()
    lib=native.library()
    model=native.inputs(ctx[2],req)
    states,_,memory=native.expand(lib,*model[:2],[0.],[0.],lead,*model[2:])
    q=states[0,-1].copy()
    model=(q,memory[0].copy(),*model[2:])
    guide_req=dict(req,origin=dict(req['origin'],sim_time=req['origin']['sim_time']+.01*lead))
    req=dict(req,guide=timing_guide(guide_req,bounds))
    results=[solve(req,bounds,model,lib,j,terminal) for j in range(12)]
    assert len(set(v['init_key'] for v in results))==12
    return sorted(results,key=rank if req['special'] else direct_rank),time.monotonic()-begin,q.tolist(),memory[0].tolist()
