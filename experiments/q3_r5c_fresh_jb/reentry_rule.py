"""Causal re-entry scheduling and extra pulse grid. No scenario inputs."""
ARMS=('tail','buffer')
STRENGTHS=tuple(s*a for a in (.0125,.025,.0375,.05,.0625,.0875) for s in (1.,-1.))
def early(state,row):
    return (state=='first' and row['mode']=='stage' and row['legs'][0]==800 and
            row['dynamic']<-.060 and row['opportunity']<.42)
def pulse_grid(state,arm):
    return STRENGTHS if state in ('first','later') and arm in ARMS else ()
def pulse(u,strength):
    import numpy as np
    assert u.shape==(2100,2) and strength in STRENGTHS
    q=u.copy()
    lim=q[:,0]/1.32
    q[:,1]=np.clip(q[:,1]+lim*np.repeat([1.,.40,-.92,-.72],525)*strength,-lim,lim)
    return q

def buffer_candidate(arm,state,station,row,u):
    """Reduce first-stage speed and yaw rate together, preserving curvature."""
    import numpy as np
    if not (arm=='buffer' and state=='first' and row['mode']=='stage'
            and row['legs'][0]==800 and .94<=row['remain']<1.00 and station>1.46):return None
    ratio=float(np.clip((station-1.04)/(station-row['remain']),.80,1.))
    v=u*ratio
    if np.min(v[:,0])<.005 or ratio>=1.:return None
    return v,ratio

def tail_candidates(checks,reconstruct):
    """Correct the tracking envelope after the predicted moving-body bottleneck."""
    import numpy as np
    parents=[]
    for c in checks:
        if c.get('kind')!='fine_trim' or not c['segment']['tracking_veto']:continue
        seg=c['segment']; tr=seg['tracking']
        if abs(c['end_angle'])>=.68 or c['progress_m']<.005:continue
        t0=int(seg['actor_min_offset'])
        if t0+40>=min(int(tr['at']),2100):continue
        parents.append(c)
    parents.sort(key=lambda c:(-c['segment']['tracking']['side_min'],-c['segment']['motion_margin_m'],c['index']))
    for parent in parents[:2]:
        u=reconstruct(parent)
        seg=parent['segment']; tr=seg['tracking']
        start=int(seg['actor_min_offset'])+5
        sign=-int(tr['side'])
        assert sign in (-1,1) and u.shape==(2100,2)
        for strength in (.065,.16,.34):
            q=u.copy()
            limit=q[start:,0]/1.32
            q[start:,1]=np.clip(q[start:,1]+sign*strength*limit,-limit,limit)
            if np.array_equal(q,u):continue
            yield parent,q,dict(start=start,base=parent['factor'],gain=sign*strength)

def fine_trials(reply):
    for item in reply['certificates']:
        if 'kind' not in item:assert reply['planner']=='native'
    return [item for item in reply['certificates'] if item.get('kind')=='fine_trim']
