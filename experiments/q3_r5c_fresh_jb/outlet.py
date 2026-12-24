"""A bounded, fully recertified exit steer for a previously feasible crossing."""
import numpy as np
import math

def lateral(pose,goal,yaw):
    return math.cos(yaw)*(pose[1]-goal[1])-math.sin(yaw)*(pose[0]-goal[0])

def score(y,ang,static,dynamic):
    # Hold some room to finish the turn when the tracking error is outward.
    aim=-math.atan2(y,1.30)
    return (abs(y)+.39*abs(ang-aim)+.09*abs(ang)
            +2.6*max(0.,.115-static)+.85*max(0.,.016-dynamic))

def alternatives(u,y):
    assert u.shape==(2100,2)
    direction=-math.copysign(1.,y)
    limit=u[:,0]/1.32
    for start in (1250,950,1500,700,1700):
        for gain in (.13,.29,.55,1.0):
            v=u.copy()
            v[start:,1]=np.clip(v[start:,1]+direction*gain*limit[start:],-limit[start:],limit[start:])
            if np.array_equal(v,u):continue
            yield v,dict(start=start,gain=direction*gain)
    # Small outward shift near the opening, followed by an inward turn.
    for i in (450,750):
        for lift in (.028,.065,.105):
            for gain in (.29,.65):
                v=u.copy()
                v[i:1250,1]-=direction*lift*limit[i:1250]
                v[1250:,1]+=direction*gain*limit[1250:]
                v[:,1]=np.clip(v[:,1],-limit,limit)
                if not np.array_equal(v,u):yield v,dict(start=i,lift=lift,gain=direction*gain)

def reserve(u,station,remain):
    ratio=float(np.clip((station-1.065)/(station-remain),.825,1.))
    v=u*ratio
    if ratio<1 and np.min(v[:,0])>=.005:return v,ratio
    return None

def needs_correction(state,static,dynamic):
    return state=='off' and static<.012 and dynamic<.010

def contract():
    assert needs_correction('off',.011,.009)
    assert not needs_correction('off',.012,.009)
    assert not needs_correction('off',.011,.010)
    for state in ('first','later'):assert not needs_correction(state,.001,.001)

    u=np.c_[np.full(2100,.097),np.linspace(-.07,.07,2100)]
    assert abs(lateral([1,2],[0,0],math.pi/2)+1)<1e-10
    for side in [-1,1]:
        alts=list(alternatives(u,side*.41))
        assert 0<len(alts)<=32
        for w,meta in alts:
            assert np.array_equal(u[:meta['start']],w[:meta['start']])
            assert np.array_equal(u[:,0],w[:,0]) and np.all(np.abs(w[:,1])<=w[:,0]/1.32)
        assert score(.2*side,-.15*side,.1,.01)<score(.5*side,.1*side,.04,.01)
    v,r=reserve(u,1.7,.96)
    assert .825<=r<1 and np.allclose(u[:,1]/u[:,0],v[:,1]/v[:,0])
    assert reserve(u,1.7,1.09) is None
    print('Outlet controls, turn bounds, mirror score and arrival buffer passed')
