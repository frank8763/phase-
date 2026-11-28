"""Fixed ideal signed-turn experiment; no legacy modules or numerical solver."""
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import time

R = Path(__file__).resolve().parents[2]
OUT = R/'runs/v2152_weekend_research_program/FIXED_SIGNED_TURN_GEOMETRY.json'
PINS = {
    'experiments/v855_renewal_worker/KNOWN_FIELD.json': 'a2c27394f18509d828790f7550cb4ab8c11393a4440af7777c0e1a4ce6e9d418',
    'runs/v2177_priest_vector_orientation/components/MATH/straight_CHECKED_RETURN.json': '97d17eafed9f7eb1978c8b2670ef74f76761798066bb8cf7f129fface5b704c1',
    'runs/v2177_priest_vector_orientation/INITIAL_VECTOR_GATE.json': '54b880a3c220c022c4ba126be19ae429d799119f52a8439aa39c4ed8cf34cad1',
}
REQUIRED = .24353421020226934
HX, HY, OFFSET = .44, .375, .3
DISTANCE, K, STEPS = .6, 1/6, 6000


def vertices(x, y, yaw, hx=HX, hy=HY):
    c, s = math.cos(yaw), math.sin(yaw)
    return [(x+c*u-s*v, y+s*u+c*v)
            for u, v in [(-hx,-hy),(hx,-hy),(hx,hy),(-hx,hy)]]


def edges(poly):
    return zip(poly, poly[1:]+poly[:1])


def point_segment(p, a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]
    t = max(0., min(1., ((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy)))
    return math.hypot(p[0]-a[0]-t*dx, p[1]-a[1]-t*dy)


def polygon_distance(a, b):
    # Exact Euclidean distance when separated. SAT gives a nonpositive
    # overlap witness otherwise; overlap magnitude is not penetration depth.
    separation = -math.inf
    for poly in (a, b):
        for p, q in edges(poly):
            nx, ny = p[1]-q[1], q[0]-p[0]
            norm = math.hypot(nx, ny)
            nx, ny = nx/norm, ny/norm
            pa = [x*nx+y*ny for x,y in a]
            pb = [x*nx+y*ny for x,y in b]
            separation = max(separation, min(pb)-max(pa), min(pa)-max(pb))
    if separation <= 0:
        return separation
    return min([point_segment(p,u,v) for p in a for u,v in edges(b)] +
               [point_segment(p,u,v) for p in b for u,v in edges(a)])


def clearances(pose, field):
    x, y, yaw = pose
    poly = vertices(x,y,yaw)
    result = [(min(a+5 for a,b in poly),'arena_xmin'),
              (min(5-a for a,b in poly),'arena_xmax'),
              (min(b+5 for a,b in poly),'arena_ymin'),
              (min(5-b for a,b in poly),'arena_ymax')]
    for i,(rx,ry,hx,hy) in enumerate(field['known_rectangles']):
        result.append((polygon_distance(poly,vertices(rx,ry,0.,hx,hy)),f'rectangle_{i}'))
    c,s = math.cos(yaw),math.sin(yaw)
    for i,(cx,cy,radius) in enumerate(field['known_circles']):
        u=(cx-x)*c+(cy-y)*s
        v=-(cx-x)*s+(cy-y)*c
        qx,qy=abs(u)-HX,abs(v)-HY
        result.append((math.hypot(max(qx,0.),max(qy,0.))+min(max(qx,qy),0.)-radius,f'circle_{i}'))
    return result


def body_pose(s, sign):
    yaw=sign*K*s
    rear_x=-4.3+math.sin(yaw)/(sign*K)
    rear_y=-2.+(1-math.cos(yaw))/(sign*K)
    return [rear_x+OFFSET*math.cos(yaw),rear_y+OFFSET*math.sin(yaw),yaw]


def execute():
    assert os.sched_getaffinity(0)=={4}, 'CPU4_REQUIRED'
    assert not OUT.exists(), 'ONE_ATTEMPT_RESULT_ALREADY_EXISTS'
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('GEOMETRY120S')))
    signal.alarm(120)
    started=time.monotonic()
    data={}
    for path,digest in PINS.items():
        raw=(R/path).read_bytes()
        assert len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==digest, 'INPUT_PIN'
        data[path]=json.loads(raw)
    field=data[next(iter(PINS))]
    saved=data[list(PINS)[1]]
    initial=data[list(PINS)[2]]
    assert len(field['known_rectangles'])==10 and len(field['known_circles'])==9
    assert initial['initial_bodycentre_pose']==[-4.,-2.,0.]
    assert initial['body_halfsizes']==[HX,HY] and initial['original_required_clearance_m']==REQUIRED
    speeds=saved['speeds']
    assert len(speeds)==21 and speeds[0]==speeds[1]==speeds[-1]==speeds[-2]==0
    length=sum(.25*(a+b) for a,b in zip(speeds,speeds[1:]))
    max_speed=max(speeds)
    max_accel=max(abs(a-b)/.5 for a,b in zip(speeds,speeds[1:]))
    assert abs(length-DISTANCE)<=1e-12 and min(speeds)>=0 and max_speed<=.1 and max_accel<=.1
    assert K<=1/1.32
    a=vertices(0.,0.,0.,1.,1.)
    assert abs(polygon_distance(a,vertices(3.,0.,0.,1.,1.))-1.)<=1e-12
    assert abs(polygon_distance(a,vertices(3.,3.,0.,1.,1.))-math.sqrt(2))<=1e-12
    assert polygon_distance(a,vertices(.5,0.,0.,1.,1.))<0
    empty=dict(known_rectangles=[],known_circles=[[2.,0.,.1]])
    assert abs(dict((name,v) for v,name in clearances([0.,0.,0.],empty))['circle_0']-1.46)<=1e-12
    initial_min=min(clearances([-4.,-2.,0.],field))[0]
    assert abs(initial_min-initial['initial_exact_clearance_m'])<=1e-12
    rmax=math.hypot(OFFSET+HX,HY)
    correction=(1+rmax*K)*DISTANCE/STEPS/2
    results=[]
    for sign in (-1,1):
        minimum=(math.inf,None,None)
        first_violation=None
        for i in range(STEPS+1):
            distance=DISTANCE*i/STEPS
            value,feature=min(clearances(body_pose(distance,sign),field))
            if value<minimum[0]: minimum=(value,distance,feature)
            if first_violation is None and value<REQUIRED: first_violation=distance
        lower=minimum[0]-correction
        verdict=('REFUSED_SAMPLED_CLEARANCE' if minimum[0]<REQUIRED else
                 'CERTIFIED_IDEAL_STATIC_GEOMETRY' if lower>=REQUIRED else
                 'UNRESOLVED_CONTINUOUS_BOUND')
        occupied=dict(field,known_circles=field['known_circles']+[[-4.,-2.,.1]])
        negative=min(clearances(body_pose(0.,sign),occupied))[0]
        assert negative<REQUIRED
        results.append(dict(sign=sign,terminal_body_pose=body_pose(DISTANCE,sign),
            fixed_terminal_yaw_rad=sign*.1,curvature_m_inv=sign*K,
            sampled_min_clearance_m=minimum[0],minimum_at_arc_m=minimum[1],limiting_feature=minimum[2],
            first_sampled_violation_arc_m=first_violation,continuous_lower_bound_m=lower,
            continuous_lower_bound_margin_m=lower-REQUIRED,verdict=verdict,
            occupied_origin_negative_clearance_m=negative,occupied_negative_refused=True))
    return dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        scope='NEW_FIXED_BOTH_SIGN_IDEAL_TURN_GEOMETRY_NOT_NATIVE_PRIEST_OR_VEHICLE',
        experiment_completed=True,rows=results,original_clearance_m=REQUIRED,
        ideal_arc_distance_m=DISTANCE,saved_speed_schedule_arc_m=length,max_speed_m_s=max_speed,
        max_piecewise_acceleration_m_s2=max_accel,continuous_control_bounds_checked=True,
        static_geometry_samples_each=STEPS+1,continuous_motion_bound_correction_m=correction,
        bound_reason='Distance to a fixed obstacle is 1-Lipschitz under body Hausdorff motion; nearest arc grid point is <=ds/2 away. Each point radius from rear <=rmax, so motion <=(1+rmax*abs(k))*ds/2.',
        analytic_oracle_cases=4,initial_saved_oracle_agreement=True,attempts=1,
        endpoint_requirement_new_not_old_optimizer_weight_tuning=True,
        input_SHA256=PINS,code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        old_modules_optimizers_NN_render_Source_Predictor_Allocator_plant_replay_audit_calls=0,
        original_common120_mechanism20_new8_counts_unchanged=True,
        navigation_fullstop_dynamic_safety_fairness_or_mechanism_qualified=False,
        provenance='LATE_LOCAL_AFTER_V2212_NOT_REMOTE_COVERED',wall_s=time.monotonic()-started)


if __name__=='__main__':
    try:
        result=execute()
    except Exception as e:
        result=dict(experiment_completed=False,error=repr(e),attempts=1,no_retry=True)
    raw=json.dumps(result,sort_keys=True,allow_nan=False,separators=(',',':')).encode()+b'\n'
    assert len(raw)<=8192
    with OUT.open('xb') as f:f.write(raw)
    print(raw.decode(),end='')
