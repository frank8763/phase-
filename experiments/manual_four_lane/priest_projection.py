"""Author PRIEST -> orientation and curvature post-projection, proposal only.

This explicitly adapted method is not unmodified author PRIEST. Calling this
module grants no Source, solver, model, safety or formal-task authority.
"""
from pathlib import Path
import hashlib,json,math,time
from experiments.v1288_baseline_interface.contract import twist

R=Path(__file__).resolve().parents[2]
IDENTITY='AUTHOR_PRIEST_PLUS_ORIENTATION_POSTPROJECTION_V1'
LOW_SPEED_IDENTITY='AUTHOR_PRIEST_PLUS_ORIENTATION_POSTPROJECTION_LOW_SPEED_V2'
SIGNED_ORIGIN_IDENTITY='AUTHOR_PRIEST_PLUS_ORIENTATION_POSTPROJECTION_SIGNED_ORIGIN_V3'
SIGNED_ORIGIN_AUTHORIZATION='runs/manual_dec01_priest_signed_origin_production/AUTHORIZATION.json'
AUTHOR_SHA='dbe9cf267c78a9f56e6169fb4c73aca9d1a20d787b0f53562e2a769e43527555'
N=20;H=10.;VMAX=.1;AMAX=.1;KMAX=1/1.32
CONTROL_PERIOD=.05
FIRST_SPEED_WEIGHT=.5*CONTROL_PERIOD/(H/N)
# These are the unchanged thresholds in the common twist contract.
MIN_ROTATING_SPEED=.005
MAX_LOW_SPEED_YAW=1e-6
FIRST_SPEED_SOLVER_MARGIN=2e-10
# Existing physical rest limits. This does not certify a complete stop.
REST_BODY_LIMIT=.003
REST_STEERING_RATE_LIMIT=.015
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def reachable_author_path(poses, rear_state, path_arrays, *, signed_initial_speed=None):
 """Bound the local author target using the shared route and terminal rest."""
 x, y, vx, vy, ax, ay = rear_state
 speed = math.hypot(vx, vy)
 if not all(math.isfinite(value) for value in rear_state) or speed > VMAX:
  raise ValueError('PRIEST_REAR_STATE_DOMAIN')
 if len(poses) < 2 or math.dist(poses[0][:2], (x, y)) > 1e-8:
  raise ValueError('PRIEST_PATH_MUST_START_AT_MEASURED_REAR')
 # Ten seconds accommodate both ramps and a cruise at the registered cap.
 if signed_initial_speed is not None:
  speed = signed_initial_speed
 upper = VMAX*H - ((VMAX-speed)**2+VMAX**2)/(2*AMAX)
 prefix = [list(poses[0])]
 distance = 0.0
 for a, b in zip(poses, poses[1:]):
  length = math.dist(a[:2], b[:2])
  if length == 0:
   continue
  if distance+length >= upper:
   fraction = (upper-distance)/length
   heading_step = math.atan2(math.sin(b[2]-a[2]), math.cos(b[2]-a[2]))
   prefix.append([a[0]+fraction*(b[0]-a[0]), a[1]+fraction*(b[1]-a[1]), a[2]+fraction*heading_step])
   break
  distance += length
  prefix.append(list(b))
 result = path_arrays(prefix)
 if result['arc_vec'][-1] > upper+1e-12:
  raise ValueError('PRIEST_AUTHOR_TARGET_OUTSIDE_REST_BOUND')
 return result


def average_first_speed(v0, v1):
 return v0 + .5*(v1-v0)*CONTROL_PERIOD/(H/N)


def first_control(speeds, curvatures, gear):
 """Average the first 0.05 s of the linearly varying collocation speed."""
 speed = gear * average_first_speed(speeds[0],speeds[1])
 yaw = speed*curvatures[0]
 if abs(speed) > VMAX or abs(yaw) > abs(speed)*KMAX+1e-12:
  raise ValueError('STRICT_UNALTERED_PROJECTED_COMMAND')
 return [float(speed),float(yaw),False]
class Problem:
 def __init__(self,np,request,author,arc,geometry,*,low_speed_gate=False,signed_origin=False):
  self.np=np;self.arc=arc;self.geometry=geometry;self.request=request
  self.h=H/N;self.pc=3*(N+1);self.vs=self.pc;self.ks=self.vs+N+1;self.total=self.ks+N
  b=request['body'];self.gear=request['gear'];v0=self.gear*b[3]
  lower=-REST_BODY_LIMIT if signed_origin else 0.
  if len(b)!=5 or self.gear not in (-1,1)or not lower<=v0<=VMAX:raise ValueError('MEASURED_INITIAL_DOMAIN')
  t=b[2];rear=np.array([b[0]-.3*math.cos(t),b[1]-.3*math.sin(t),t])
  if abs(v0)<1e-8:
   if abs(b[4])>1e-8:raise ValueError('REST_WITH_NONZERO_YAW_RATE')
   k0=0.
  else:k0=b[4]/b[3]
  if abs(k0)>KMAX:raise ValueError('MEASURED_INITIAL_CURVATURE')
  self.signed_recovery=v0<0.
  self.first_speed_limit = None
  if low_speed_gate and abs(k0)*MIN_ROTATING_SPEED > MAX_LOW_SPEED_YAW:
   # Curvature is fixed to the measurement on this interval. The two
   # admissible speed intervals are linear in the first free speed knot.
   slow_upper = MAX_LOW_SPEED_YAW/abs(k0)
   max_delta = AMAX*self.h
   reachable_low = average_first_speed(v0,max(0.,v0-max_delta))
   reachable_high = average_first_speed(v0,min(VMAX,v0+max_delta))
   if v0 < MIN_ROTATING_SPEED and reachable_low <= slow_upper:
    limit = max(reachable_low,slow_upper-FIRST_SPEED_SOLVER_MARGIN)
    self.first_speed_limit = (-1,limit)
   else:
    limit = max(MIN_ROTATING_SPEED,min(reachable_high,MIN_ROTATING_SPEED+FIRST_SPEED_SOLVER_MARGIN))
    self.first_speed_limit = (1,limit)
  speeds=np.linspace(v0,0.,N+1);curves=np.full(N,k0);poses=[rear]
  if self.signed_recovery:
   speeds[1:]=0.
   speeds[1]=min(AMAX*self.h+v0, max(0.,v0-v0/FIRST_SPEED_WEIGHT))
  for i in range(N):poses.append(arc(poses[-1],self.gear*speeds[i],self.gear*speeds[i+1],curves[i],self.h)[0])
  self.initial_full=np.r_[np.asarray(poses).ravel(),speeds,curves]
  fixed=set(range(3))|{self.vs,self.vs+N,self.ks}
  self.free=np.array([i for i in range(self.total)if i not in fixed],int)
  self.initial=self.initial_full[self.free].copy();self.reference=self.initial_full.copy()
  cx=author['coefficients_x'];cy=author['coefficients_y']
  if len(cx)!=11 or len(cy)!=11:raise ValueError('AUTHOR_ORDER10_COEFFICIENTS')
  for i,u in enumerate(np.linspace(0.,1.,N+1)):
   basis=[math.comb(10,j)*u**j*(1-u)**(10-j)for j in range(11)]
   self.reference[3*i]=sum(a*b for a,b in zip(basis,cx));self.reference[3*i+1]=sum(a*b for a,b in zip(basis,cy))
  self.scale=np.ones(self.total);self.scale[:self.pc]=np.tile([.6,.6,1.],N+1);self.scale[self.vs:self.ks]=VMAX;self.scale[self.ks:]=KMAX
 def full(self,z):
  a=self.np.asarray(z,float)
  if a.shape!=self.initial.shape or not self.np.isfinite(a).all():raise ValueError('PROJECTION_VARIABLES')
  x=self.initial_full.copy();x[self.free]=a;return x
 def bounds(self):
  np=self.np;lo=np.full(self.total,-np.inf);hi=np.full(self.total,np.inf)
  lo[self.vs:self.ks]=0.;hi[self.vs:self.ks]=VMAX;lo[self.ks:]=-KMAX;hi[self.ks:]=KMAX
  return lo[self.free],hi[self.free]
 def objective(self,z):
  d=self.full(z)-self.reference;s=self.scale
  return float(.5*self.np.dot(d/s,d/s)),(d/(s*s))[self.free]
 def evaluate(self,z):
  np=self.np;x=self.full(z);p=x[:self.pc].reshape(-1,3);v=x[self.vs:self.ks];k=x[self.ks:];eq=[];je=[];ineq=[];ji=[];clear=[]
  def shape(pose,jpose,elapsed):
   t=pose[2];body=[pose[0]+.3*math.cos(t),pose[1]+.3*math.sin(t),t]
   transform=np.array([[1.,0.,-.3*math.sin(t)],[0.,1.,.3*math.cos(t)],[0.,0.,1.]])
   causal=self.request['causal'];support=None if causal is None else self.geometry.support_at(causal['periodic'],self.request['sim_time']+elapsed)
   values,jac,_=self.geometry.feature(body,self.request['public_known'],support)
   clear.extend(values);ineq.extend((np.asarray(values)/self.geometry.REQUIRED-1.-1e-7).tolist())
   ji.extend((np.asarray(jac)@transform@jpose/self.geometry.REQUIRED).tolist())
  for i in range(N+1):
   jp=np.zeros((3,self.total));jp[:,3*i:3*i+3]=np.eye(3);shape(p[i],jp,i*self.h)
  for i in range(N):
   g=self.gear;value,jp,jv0,jv1,jk=self.arc(p[i],g*v[i],g*v[i+1],k[i],self.h)
   eq.extend((p[i+1]-value).tolist());j=np.zeros((3,self.total));j[:,3*i:3*i+3]=-jp;j[:,3*(i+1):3*(i+1)+3]=np.eye(3);j[:,self.vs+i]=-g*jv0;j[:,self.vs+i+1]=-g*jv1;j[:,self.ks+i]=-jk;je.extend(j.tolist())
   mid,jp,jv0,jv1,jk=self.arc(p[i],g*v[i],g*.5*(v[i]+v[i+1]),k[i],.5*self.h)
   j=np.zeros((3,self.total));j[:,3*i:3*i+3]=jp;j[:,self.vs+i]=g*(jv0+.5*jv1);j[:,self.vs+i+1]=g*.5*jv1;j[:,self.ks+i]=jk;shape(mid,j,(i+.5)*self.h)
   a=(v[i+1]-v[i])/self.h;ineq.append(1-(a/AMAX)**2);j=np.zeros(self.total);j[self.vs+i]=2*a/(AMAX*AMAX*self.h);j[self.vs+i+1]=-2*a/(AMAX*AMAX*self.h);ji.append(j.tolist())
  if self.first_speed_limit is not None:
   direction,limit=self.first_speed_limit
   first_speed=average_first_speed(v[0],v[1])
   ineq.append(direction*(first_speed-limit)/MIN_ROTATING_SPEED)
   j=np.zeros(self.total);j[self.vs+1]=direction*FIRST_SPEED_WEIGHT/MIN_ROTATING_SPEED;ji.append(j.tolist())
  if self.signed_recovery:
   first_speed=average_first_speed(v[0],v[1])
   ineq.append((first_speed-FIRST_SPEED_SOLVER_MARGIN)/MIN_ROTATING_SPEED)
   j=np.zeros(self.total);j[self.vs+1]=FIRST_SPEED_WEIGHT/MIN_ROTATING_SPEED;ji.append(j.tolist())
   if v[1] >= 0.:
    # Check the turnaround itself in addition to all original collocation
    # samples. The common vehicle predictor still checks the exact full state.
    elapsed=self.h*(-v[0])/(v[1]-v[0])
    turning=self.arc(p[0],self.gear*v[0],0.,k[0],elapsed)[0]
    t=turning[2]
    body=[turning[0]+.3*math.cos(t),turning[1]+.3*math.sin(t),t]
    causal=self.request['causal']
    support=None if causal is None else self.geometry.support_at(causal['periodic'],self.request['sim_time']+elapsed)
    clear.extend(self.geometry.feature(body,self.request['public_known'],support)[0])
  return dict(equalities=np.asarray(eq),equality_jacobian=np.asarray(je)[:,self.free],inequalities=np.asarray(ineq),inequality_jacobian=np.asarray(ji)[:,self.free],minimum_clearance=min(clear),poses=p,speeds=v,curvatures=k)
def project(request,author,*,np,minimize,load,admission,record,low_speed_gate=False,signed_origin=False,departure=False,
            straight_departure=False,steering_transition=False):
 a=admission()
 if (a.get('scope')!='FRESH_AUTHOR_PRIEST_ORIENTATION_POSTPROJECTION_ONLY'or a.get('models_authorized')is not False
     or a.get('actual_remote_source_verified')is not True or a.get('maximum_projection_calls')!=1
     or a.get('implementation_sha256')!=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
     or a.get('input_sha256')!=digest(request)or time.time()>=a['deadline_unix']):
  raise ValueError('FRESH_REAL_PROJECTION_AUTHORITY_REQUIRED')
 counts=author['optimizer_accounting']
 if (author.get('kind')!='PRIEST_AUTHOR_POLYNOMIAL_PROPOSAL'or author.get('input_sha256')!=request['author_input_sha256']
     or counts['optimizer_calls']!=1 or counts['inflight_unknown']or counts['author_core_source_sha256']!=AUTHOR_SHA
     or author['origin_native']!=request['native_tick']or author['origin_sim_time']!=request['sim_time']
     or author['run_id']!=request['run_id']or author['gear']!=request['gear']or author['horizon_s']!=H):
  raise ValueError('ACTUAL_SAME_ORIGIN_AUTHOR_CEM_RESULT_REQUIRED')
 arc=load('orientation_exact_arc',R/'experiments/v2177_priest_vector_orientation/collocation.py').arc
 geometry=load('orientation_full_body_geometry',R/'experiments/v2176_sccr_common_plant_component/geometry.py')
 p=Problem(np,request,author,arc,geometry,low_speed_gate=low_speed_gate,signed_origin=signed_origin);lo,hi=p.bounds();record('PROJECTION_INPUT.json',dict(request=request,author=author,initial=p.initial.tolist(),maximum_calls=1,physical_authority=False))
 cache={}
 def evaluate(z):
  if time.time()>=a['deadline_unix']:raise TimeoutError('ORIGINAL_PROJECTION_DEADLINE')
  key=np.asarray(z,float).tobytes()
  if cache.get('key')!=key:cache.clear();cache.update(key=key,value=p.evaluate(z))
  return cache['value']
 identity=SIGNED_ORIGIN_IDENTITY if signed_origin else LOW_SPEED_IDENTITY if low_speed_gate else IDENTITY
 if departure:
  from experiments.manual_dec01_remaining import priest_departure
  if not signed_origin or not low_speed_gate:
   raise ValueError('PRIEST_DEPARTURE_REQUIRES_ORIGINAL_SIGN_AND_YAW_GATES')
  identity=priest_departure.STRAIGHT_IDENTITY if straight_departure else priest_departure.IDENTITY
  if steering_transition:
   identity=priest_departure.TRANSITION_IDENTITY
 record('PROJECTION_ATTEMPT.json',dict(calls=1,inflight=True,identity=identity))
 answer=minimize(lambda z:p.objective(z)[0],p.initial,jac=lambda z:p.objective(z)[1],bounds=list(zip(lo,hi)),
  constraints=[dict(type='eq',fun=lambda z:evaluate(z)['equalities'],jac=lambda z:evaluate(z)['equality_jacobian']),dict(type='ineq',fun=lambda z:evaluate(z)['inequalities'],jac=lambda z:evaluate(z)['inequality_jacobian'])],
  method='SLSQP',options=dict(maxiter=200,ftol=1e-10,disp=False))
 z=np.asarray(answer.x,float);raw=dict(success=bool(answer.success),status=int(answer.status),message=str(answer.message),x_bytes_hex=z.tobytes().hex(),x_shape=list(z.shape),x_dtype=str(z.dtype),calls=1,internal_optimizer_work=None)
 record('PROJECTION_RAW_RETURN.json',raw)
 if z.shape!=p.initial.shape or not np.isfinite(z).all():raise ValueError('NONFINITE_PROJECTOR_RETURN')
 check=p.evaluate(z);passed=bool(answer.success and answer.status==0 and abs(check['equalities']).max()<=1e-8 and check['inequalities'].min()>=-1e-8 and check['minimum_clearance']>=geometry.REQUIRED and (z>=lo).all()and(z<=hi).all())
 proposal=None
 if passed:
  command=first_control(check['speeds'],check['curvatures'],request['gear'])
  if departure:
   command=priest_departure.drive_setpoint(command,gear=request['gear'],measured_speed=request['body'][3])
   if steering_transition:
    command=priest_departure.steering_transition(command,request['native_tick'],request['body'][3],
                                                request['previous_front_steering_rad'],check['curvatures'][1])
   elif straight_departure:
    command=priest_departure.straight_departure(command,request['native_tick'])
  if signed_origin and command[0]*request['gear']<0.:
   passed=False
  if low_speed_gate:
   try:
    twist(*command[:2])
   except ValueError:
    passed=False
  if passed:
   proposal=dict(raw_request=command,origin_native=request['native_tick'],actual_execution_permitted=False,identity=identity)
 return dict(passed=passed,proposal=proposal,identity=identity,author_core_executed=True,unmodified_author_method=False,projection_calls=1,minimum_sampled_clearance=float(check['minimum_clearance']),maximum_equality_residual=float(abs(check['equalities']).max()),physical_safety_certified=False,whole_navigation_passed=False)
