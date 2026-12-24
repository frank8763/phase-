"""Tighten the same public frequency range using causal interval constraints."""
import numpy as np
from experiments.v2855_confirmation_offline_runtime_adapters.tracking import CausalTracker
from experiments.v2870_confirmation_g2_dynamic_inputs.public_support import FAMILIES
from experiments.v2945_d302_joint_causal_envelope import support as poly

def derive(ctx,public,family,history):
    runner,_,_,policy=ctx
    factory=runner.committed.reference.modules()[1].ref.GATES["RP-CCR-AXIS"]
    tracker=CausalTracker(factory,public,family)
    for scan in history:tracker.observe(scan)
    clock=tracker.clock
    ages=np.arange(4301)*.01
    mode,base=tracker.bounds(ages,runner.worker.periodic,policy.union_belief,axis_only=False)
    obs=[r for r in tracker.history if r[0]>=clock-40.]
    spec=FAMILIES[family]
    a=spec.moving_axis
    low,high=[x.copy() for x in base]
    if len(obs)>=3:
        # One family per process. Keep all 80 cells and a rigorous .1 s interpolation error.
        lo,hi=map(float,spec.moving_anchor)
        poly.ANCHOR=(lo,hi)
        poly.CENTER=np.array([(lo+hi)/2,0.,0.])
        poly.RADIUS=np.array([(hi-lo)/2,.70,.70])
        poly.LIMITS=poly.FACES@poly.CENTER+np.tile(poly.RADIUS,2)
        l,h,_,_,_=poly.derive(obs,clock,ages[::10])
        err=.70*.075**2*.1**2/8+1e-8
        low[:,a]=np.maximum(low[:,a],np.interp(ages,ages[::10],l)-err)
        high[:,a]=np.minimum(high[:,a],np.interp(ages,ages[::10],h)+err)
        assert (low<=high).all()
    return mode,base,(low,high),len(obs)
