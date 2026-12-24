"""Four bounded proposals, using normalized local turn and forward effort."""
import math

def intents(turn,drive):
    assert math.isfinite(turn) and math.isfinite(drive)
    turn=max(-1.,min(1.,turn)); drive=max(0.,min(1.,drive))
    side=1 if turn>=0 else -1
    bend=.25+.65*abs(turn)
    return [dict(turn=sgn*bend,pace=(.50+.5*drive)*factor,
                 phase=(1-drive)*.5+.5*delay)
            for delay,factor in [(0,1.),(1,.6)] for sgn in (side,-side)]

def bearing(state,target):
    dx,dy=target[0]-state[0],target[1]-state[1]
    return math.remainder(math.atan2(dy,dx)-state[2],math.tau)

def geometric(state,target):
    a=bearing(state,target)
    return [max(-1.,min(1.,2*math.sin(a))),max(.2,math.cos(a))]

def waypoint(path,start,xy):
    # A planning step can traverse several original waypoint disks.
    import numpy as np
    i=start+int(np.linalg.norm(path[start:]-xy,axis=1).argmin())
    along=np.r_[0.,np.linalg.norm(np.diff(path[i:],axis=0),axis=1).cumsum()]
    return min(len(path)-1,i+int(np.searchsorted(along,.45)))
