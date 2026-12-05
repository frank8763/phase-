"""Conservative position tiles from the original discrete first-return model."""
import math

import numpy as np

SAMPLES = np.arange(38)*.08
SENTINEL = len(SAMPLES)
GRID = np.r_[SAMPLES,3.]
TILE = .02
PAD = 2e-5
RADIUS = .10
NOISE = .06
RANGE_PAD = 2e-5
TILE_CAP = 12000


def geometry(scan, rects, circles):
    angles = [float(scan["yaw"])+2.*math.pi*i/32 for i in range(32)]
    directions = np.array([(math.cos(t),math.sin(t)) for t in angles],dtype=np.float32)
    xy = np.asarray(scan["xy"], dtype=np.float32)
    points = (xy[None,None,:]+directions[:,None,:]*SAMPLES.astype(np.float32)[None,:,None]).astype(float)
    known = np.any((points < -5.) | (points > 5.),axis=2)
    for x,y,hx,hy in np.asarray(rects,np.float32).astype(float):
        known |= np.all(np.abs(points-[x,y]) <= [hx,hy],axis=2)
    for x,y,radius in np.asarray(circles,np.float32).astype(float):
        known |= np.sum((points-[x,y])**2,axis=2)<=radius**2
    return points, np.where(known.any(axis=1),known.argmax(axis=1),SENTINEL)


def tiles(lo,hi):
    edges = [np.linspace(low,high,max(1,math.ceil((high-low)/TILE))+1) for low,high in zip(lo,hi,strict=True)]
    lowers = np.column_stack([p.ravel() for p in np.meshgrid(*(edge[:-1] for edge in edges),indexing="ij")])
    uppers = np.column_stack([p.ravel() for p in np.meshgrid(*(edge[1:] for edge in edges),indexing="ij")])
    return lowers,uppers


def contract(scan, rects, circles, lower, upper):
    points, known = geometry(scan,rects,circles)
    ranges = np.asarray(scan["ranges"],dtype=float)
    active = np.flatnonzero((ranges>.05) & (ranges<3.-NOISE-1e-5))
    candidates = np.ceil(np.maximum((upper-lower)/TILE,1)).astype(int)
    original = lower.tolist(),upper.tolist()
    if np.prod(candidates) > TILE_CAP:
        return (*original,{"fallback":"tile_limit","retained_cells":None,"reliable_rays":len(active)})
    lo,hi = tiles(lower,upper)
    for ray in active:
        allowed = np.flatnonzero(np.abs(GRID-ranges[ray])<=NOISE+RANGE_PAD)
        if not len(allowed) or allowed[0]>known[ray]:
            return (*original,{"fallback":"inconsistent_range","retained_cells":None,"reliable_rays":len(active)})
        if known[ray] not in allowed:
            sites = points[ray,allowed[allowed<known[ray]]]
            distance = np.maximum(np.maximum(lo[:,None,:]-sites,sites-hi[:,None,:]),0.)
            possible = np.any(np.sum(distance**2,axis=2)<=(RADIUS+PAD)**2,axis=1)
            lo,hi=lo[possible],hi[possible]
        sites = points[ray,:allowed[0]]
        if len(sites) and len(lo):
            furthest = np.maximum(abs(lo[:,None,:]-sites),abs(hi[:,None,:]-sites))
            impossible = np.any(np.sum(furthest**2,axis=2)<(RADIUS-PAD)**2,axis=1)
            lo,hi=lo[~impossible],hi[~impossible]
        if not len(lo):
            return (*original,{"fallback":"empty_contract","retained_cells":0,"reliable_rays":len(active)})
    return lo.min(axis=0).tolist(),hi.max(axis=0).tolist(),{"fallback":None,"retained_cells":len(lo),"reliable_rays":len(active)}


def audit_clean(scan, rects, circles, true_xy):
    points, known = geometry(scan,rects,circles)
    delta = points-np.asarray(true_xy,dtype=np.float32)
    hits = np.sum(delta**2,axis=2)<=float(np.float32(RADIUS))**2
    present = np.where(hits.any(axis=1),hits.argmax(axis=1),SENTINEL)
    samples = GRID[np.minimum(known,present)]
    return float(np.max(np.abs(samples-np.asarray(scan["raw_lidar"])*3.)))
