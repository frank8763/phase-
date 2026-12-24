"""Only basis SEARCH is accelerated. The original outward dual bound verifies every guess."""
import ctypes as C
import hashlib, json, time
from pathlib import Path
import numpy as np
from experiments.v2945_d302_joint_causal_envelope import support as poly
from experiments.v2870_confirmation_g2_dynamic_inputs.public_support import FAMILIES
D=Path(__file__).resolve().parent
R=D.parents[1]/'runs'/D.name
_lib=None
def accel():
    global _lib
    if _lib is None:
        path=R/'bases.so'
        assert hashlib.sha256(path.read_bytes()).hexdigest()==json.loads((R/'BUILD.json').read_bytes())['binary']
        a=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
        u=np.ctypeslib.ndpointer(dtype=np.uint8,flags='C_CONTIGUOUS')
        _lib=C.CDLL(str(path)).propose_bases
        _lib.argtypes=[a,a,C.c_int,a,C.c_int,u]
        _lib.restype=C.c_int
    return _lib

def tightened(obs,t,ages):
    propose=accel();hi=np.full(len(ages),-np.inf);lo=-hi.copy()
    excluded=0;fallback=0;digest=hashlib.sha256()
    assert len(poly.EDGES)==81
    for j in range(80):
        N,L,w,dw=poly.system(obs,t,j)
        assert 22<=len(N)<256 and N.shape==(len(L),3)
        V=poly.directions(ages,w)
        V=np.ascontiguousarray(np.vstack((V,-V)),dtype=float)
        I=np.zeros(V.shape,dtype=np.uint8)
        k=propose(np.ascontiguousarray(N),np.ascontiguousarray(L),len(L),V,len(V),I)
        assert k==-1 or 6<=k<len(N)
        digest.update(bytes([k+1]))
        if k>=0:
            # The witness may only cite constraints already defined before row k.
            assert int(I[0].max())<k
            bound=poly.dual(N,L,-N[k:k+1],I[:1])[0]
            digest.update(I[:1].tobytes())
            if bound < -L[k]-poly.ROUNDING:
                excluded+=1
                continue
            # If the suggested exclusion cannot be certified, retain the full cell.
            fallback+=1; I[:]=[0,1,2]
        assert int(I.max())<len(N)
        digest.update(I.tobytes())
        values=poly.dual(N,L,V,I).reshape((2,-1))
        err=poly.AMPLITUDE*abs(ages)*dw+poly.ROUNDING
        hi=np.maximum(hi,values[0]+err)
        lo=np.minimum(lo,-values[1]-err)
    assert excluded<80 and np.isfinite(lo).all() and np.isfinite(hi).all() and (lo<=hi).all()
    return lo,hi,dict(excluded=excluded,fallback=fallback,bases_sha=digest.hexdigest())

def snapshot(ctx,family,tr):
    begin=time.monotonic()
    runner,_,_,policy=ctx
    tau=np.arange(4301)*.01
    name,base=tr.bounds(tau,runner.worker.periodic,policy.union_belief,axis_only=False)
    basic=time.monotonic()-begin
    recent=[v for v in tr.history if v[0]>=tr.clock-40.]
    spec=FAMILIES[family];a=spec.moving_axis
    low,high=(v.copy()for v in base);record=dict(excluded=0,fallback=0,bases_sha=None)
    if len(recent)>=3:
        lo,hi=map(float,spec.moving_anchor)
        poly.ANCHOR=(lo,hi)
        poly.CENTER=np.array([(lo+hi)/2,0.,0.])
        poly.RADIUS=np.array([(hi-lo)/2,.70,.70])
        poly.LIMITS=poly.FACES@poly.CENTER+np.tile(poly.RADIUS,2)
        l,h,record=tightened(recent,tr.clock,tau[::10])
        err=.70*.075**2*.1**2/8+1e-8
        low[:,a]=np.maximum(low[:,a],np.interp(tau,tau[::10],l)-err)
        high[:,a]=np.minimum(high[:,a],np.interp(tau,tau[::10],h)+err)
        assert (low<=high).all()
    record.update(base_s=basic,poly_s=time.monotonic()-begin-basic,history=len(recent))
    return 'joint_'+name,base,(low,high),recent,record

def trimmed_union(base, observations, t, family):
    """Build a causal, wider pre-screen box from the current recent history.
    It is used only to rank candidates. The original box remains the release
    certificate and is never replaced by this projection.
    """
    base_lo,base_hi=(np.asarray(v,dtype=float).copy() for v in base)
    assert base_lo.shape==base_hi.shape==(4301,2) and np.isfinite(base_lo).all() and np.isfinite(base_hi).all()
    obs=np.asarray(observations,dtype=float).reshape(-1,3) if observations is not None else np.empty((0,3))
    spec=FAMILIES[family]; a=spec.moving_axis
    if len(obs)<3:
        return (base_lo,base_hi),dict(history=0,excluded=0,fallback=0,bases_sha=None)
    obs=obs[np.isfinite(obs).all(axis=1)]
    obs=obs[(obs[:,0]<=float(t)+1e-7)&(obs[:,0]>=float(t)-40.-1e-7)]
    if len(obs)<3:
        return (base_lo,base_hi),dict(history=int(len(obs)),excluded=0,fallback=0,bases_sha=None)
    obs=obs[np.argsort(obs[:,0])]
    if len(obs)>80: obs=obs[-80:]
    lo,hi=map(float,spec.moving_anchor)
    poly.ANCHOR=(lo,hi)
    poly.CENTER=np.array([(lo+hi)/2,0.,0.])
    poly.RADIUS=np.array([(hi-lo)/2,.70,.70])
    poly.LIMITS=poly.FACES@poly.CENTER+np.tile(poly.RADIUS,2)
    tau=np.arange(4301,dtype=float)*.01
    l,h,record=tightened(obs,float(t),tau[::10])
    err=.70*.075**2*.1**2/8+1e-8
    qlo=np.interp(tau,tau[::10],l)-err
    qhi=np.interp(tau,tau[::10],h)+err
    # Candidate-ranking uncertainty is the union of the public snapshot and
    # the recent-history projection. This never relaxes the actual release.
    out_lo,out_hi=base_lo.copy(),base_hi.copy()
    out_lo[:,a]=np.minimum(out_lo[:,a],qlo)
    out_hi[:,a]=np.maximum(out_hi[:,a],qhi)
    assert (out_lo<=out_hi).all()
    record.update(history=int(len(obs)),union_axis=int(a))
    return (out_lo,out_hi),record
