"""One revalidation of the unmodified winner, following causal remeasurement."""
import math
import numpy as np
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2870_confirmation_g2_dynamic_inputs.forecast import dynamic_proof
from experiments.v2855_confirmation_offline_runtime_adapters.budget import PREDICTION_FLOOR_M as F
from experiments.v2870_confirmation_g2_dynamic_inputs.public_support import FAMILIES
from local_margin import tracking
from rpccr_whole_track_guard import protect

def extend(bounds,n,family):
    lo,hi=(np.asarray(v,dtype=float) for v in bounds)
    assert lo.shape==hi.shape==(4301,2)
    if n<=4301:return lo[:n],hi[:n]
    # Only the moving coordinate may change. Enlarge the set beyond 43 s
    # using the public amplitude and angular-frequency bounds, not truth.
    extra=np.zeros((n-4301,2))
    extra[:,FAMILIES[family].moving_axis]=.70*.075*np.arange(1,n-4300)*.01+1e-8
    return np.vstack((lo,lo[-1]-extra)),np.vstack((hi,hi[-1]+extra))

def review(ctx,public,root,task,u,action,guard,bounds,family,*,planning=False,prior=None,stress_box=None):
    runner,_,fixed,policy=ctx
    prefix=np.vstack((np.zeros((guard,2)),u))
    # A look-ahead check is a non-releasable prediction on the same measured
    # root. The immediate release path below uses prior=None without exception.
    if prior is not None:
        assert planning and action=='motion' and len(prior) in (800,1600,2100)
        prefix=np.vstack((np.zeros((guard,2)),prior,np.zeros((1000,2)),u))
        guard+=len(prior)+1000
    seq=np.vstack((prefix,np.zeros((2200,2))))
    static,poses=entry.certify(runner,fixed,policy,public,root,seq)
    box=extend(bounds,len(poses),family)
    proof=dynamic_proof(runner,policy,public,static,poses,box)
    extra=protect(tracking(prefix,proof,poses,runner,policy,public,'full'))
    progress=math.dist(poses[guard,:2],task['goal_xy'])-math.dist(poses[-1,:2],task['goal_xy'])
    field=policy.Gate(public).footprint
    gap=policy.motion_tracker.paired_rectangle_clearance(field,poses,(box[0]+box[1])/2,(box[1]-box[0])/2)-runner.committed.shared.PADDING
    static_gap=policy.pose_values(field,poses)-runner.committed.shared.GEOMETRY_PADDING
    spans={'guard':slice(0,guard+1),'action':slice(guard,len(prefix)+1),'brake':slice(len(prefix),None)}
    margins={name:{'static':float(static_gap[s].min()-F),'dynamic':float(gap[s].min()-F)} for name,s in spans.items()}
    reason='approved'
    if not all(proof[k] for k in ('legal','gear_sign_valid','stopped')):reason='review_dynamics'
    elif proof['static_lower_m']<F:reason='review_static'
    elif proof['actor_lower_m']<F:reason='review_dynamic'
    elif not proof['admitted']:reason='review_other_gate'
    elif extra['refresh']:reason='review_tracking'
    elif action=='motion' and progress<.005:reason='review_progress'
    info=dict(proof=proof,tracking=extra,margins=margins,progress_m=progress,allow=reason=='approved',reason=reason)
    if stress_box is not None:
        # This is a causal pre-screen only.  The original box above remains
        # the release certificate and all safety gates still use it.
        assert planning
        raw_sb=tuple(np.asarray(v,dtype=float) for v in stress_box)
        assert raw_sb[0].shape==raw_sb[1].shape==(4301,2) and (raw_sb[0]<=raw_sb[1]).all()
        sb=extend(raw_sb,len(poses),family)
        assert sb[0].shape==sb[1].shape==box[0].shape and (sb[0]<=sb[1]).all()
        sp=dynamic_proof(runner,policy,public,static,poses,sb)
        sgap=policy.motion_tracker.paired_rectangle_clearance(field,poses,(sb[0]+sb[1])/2,(sb[1]-sb[0])/2)-runner.committed.shared.PADDING
        smargins={name:{'static':float(static_gap[s].min()-F),'dynamic':float(sgap[s].min()-F)} for name,s in spans.items()}
        sreason='approved'
        if not all(sp[k] for k in ('legal','gear_sign_valid','stopped')):sreason='review_dynamics'
        elif sp['static_lower_m']<F:sreason='review_static'
        elif sp['actor_lower_m']<F:sreason='review_dynamic'
        elif not sp['admitted']:sreason='review_other_gate'
        elif extra['refresh']:sreason='review_tracking'
        elif progress<.005:sreason='review_progress'
        info['stress']=dict(proof=sp,margins=smargins,allow=sreason=='approved',
                            reason=sreason,box_axis='moving_union')
    if planning:
        info['projected_start']=poses[guard,:3].tolist()
        info['projected_end']=poses[-1,:3].tolist()
    return info
