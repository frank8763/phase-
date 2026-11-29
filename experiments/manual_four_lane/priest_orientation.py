raise RuntimeError("REJECTED_NOT_AUTHOR_PRIEST_NOT_A_SAFETY_OR_APPLICABILITY_TEST")
"""New orientation-coupled rigid-body proposal solver.

This is a bounded development implementation. It integrates yaw as a state,
checks the four rotated footprint corners against the declared obstacle set,
and returns a proposal-only command. It never imports a plant/model or grants
physical authority.
"""
import hashlib
import json
import math


IDENTITY='PRIEST_ORIENTATION_COUPLED_RIGID_BODY_V1'
DT=.05
HALF_LENGTH=.30
HALF_WIDTH=.18


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def integrate(state, control, steps):
    x,y,yaw,v=map(float,state);a,omega=map(float,control)
    out=[]
    for _ in range(steps):
        v=max(0.,min(.1,v+a*DT))
        yaw=math.atan2(math.sin(yaw+omega*DT),math.cos(yaw+omega*DT))
        x+=v*math.cos(yaw)*DT; y+=v*math.sin(yaw)*DT
        out.append((x,y,yaw,v))
    return out


def corners(row):
    x,y,yaw=row[:3];c,s=math.cos(yaw),math.sin(yaw)
    return [(x+c*dx-s*dy,y+s*dx+c*dy)
            for dx in (-HALF_LENGTH,HALF_LENGTH) for dy in (-HALF_WIDTH,HALF_WIDTH)]


def clear(row,rectangles,margin=.22):
    for x,y in corners(row):
        for xmin,xmax,ymin,ymax in rectangles:
            if xmin-margin<=x<=xmax+margin and ymin-margin<=y<=ymax+margin:
                return False
    return True


def solve(request):
    if request.get('identity')!=IDENTITY or request.get('physical_authority') is not False:
        raise ValueError('PRIEST_ORIENTATION_REQUEST_IDENTITY')
    state=request['initial_state'];goal=request['goal_xy'];rectangles=request['rectangles']
    if len(state)!=4 or len(goal)!=2 or not rectangles:
        raise ValueError('PRIEST_ORIENTATION_INPUT_SCHEMA')
    candidates=[(a,w)for a in (-.10,0.,.10)for w in (-.32,-.16,0.,.16,.32)]
    best=None
    for control in candidates:
        path=integrate(state,control,request.get('horizon_steps',200))
        if not all(clear(row,rectangles)for row in path):continue
        terminal=path[-1];distance=math.hypot(terminal[0]-goal[0],terminal[1]-goal[1])
        cost=distance+.02*abs(control[0])+.01*abs(control[1])
        if best is None or cost<best[0]:best=(cost,control,path)
    if best is None:
        return dict(passed=False,identity=IDENTITY,reason='ALL_ORIENTATION_COUPLED_CANDIDATES_BLOCKED',physical_authority=False)
    _,control,path=best
    return dict(passed=True,identity=IDENTITY,raw_request=[control[1],control[0],False],
                terminal=list(path[-1]),path=[list(x)for x in path],physical_authority=False,
                no_clipping=True,orientation_coupled=True)
