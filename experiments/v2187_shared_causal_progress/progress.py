"""Measured-only single-segment cursor; no actuation or cusp-transition API."""
import ast,copy,hashlib,json,math
from pathlib import Path
R=Path(__file__).resolve().parents[2]
OBS='experiments/v1922_dwa_five_admission_checked/observation.py'
CLOCK='experiments/v1694_shared_observation_closure/contract.py'

def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def functions(path,names,env):
 tree=ast.parse(path.read_text());body=[copy.deepcopy(n)for n in tree.body if isinstance(n,ast.FunctionDef)and n.name in names];assert {n.name for n in body}==set(names)
 scope=dict(env);exec(compile(ast.Module(body=body,type_ignores=[]),str(path),'exec'),scope);return scope
def finite(v,n):assert type(v)in(list,tuple)and len(v)==n and all(type(x)in(int,float)and math.isfinite(x)for x in v)
def wrap(x):return math.atan2(math.sin(x),math.cos(x))

class MeasuredProgress:
 def __init__(self,*,path,source,route_source_sha256,episode_id,origin_packet_sha256):
  assert type(episode_id)is str and episode_id
  assert type(path)is list and 2<=len(path)<=10000
  for p in path:finite(p,4);assert p[3]in[-1,1]
  self.path=copy.deepcopy(path);self.route_hash=digest(path);self.source_hash=route_source_sha256
  assert type(route_source_sha256)is str and len(route_source_sha256)==64
  for n in [OBS,CLOCK]:assert source[n]==sha(R/n),'OBSERVATION_SOURCE_CHANGED'
  clock=functions(R/CLOCK,['native_clock','scan_only'],dict(copy=copy,math=math,NATIVE_DT=.01,CLOCK_TOLERANCE=1e-8,SCAN_KEYS=('native_tick','time','xy','yaw','ranges')))
  self.verify=functions(R/OBS,['verify'],dict(copy=copy,math=math,digest=digest,scan_only=clock['scan_only']))['verify']
  assert type(origin_packet_sha256)is str and len(origin_packet_sha256)==64
  self.origin_hash=origin_packet_sha256;self.episode=episode_id;self.tick=-1;self.arc=0.;self.rear=None;self.poisoned=False
  self.gear=int(path[1][3]);self.end=next((i-1 for i in range(2,len(path))if path[i][3]!=self.gear),len(path)-1)
  self.lengths=[0.]
  for a,b in zip(path[:self.end],path[1:self.end+1]):
   d=math.dist(a[:2],b[:2]);assert d>1e-10,'ZERO_LENGTH_ROUTE_EDGE';self.lengths.append(self.lengths[-1]+d)
 def pose(self,s):
  s=min(max(s,0.),self.lengths[-1]);i=next((i for i in range(self.end)if self.lengths[i+1]>=s-1e-12),self.end-1)
  a,b=self.path[i:i+2];t=(s-self.lengths[i])/(self.lengths[i+1]-self.lengths[i])
  return [a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]),a[2]+t*wrap(b[2]-a[2]),float(self.gear)]
 def observe(self,receipt,*,route_sha256,episode_id):
  assert not self.poisoned,'POISONED_PROGRESS';self.poisoned=True
  assert route_sha256==self.route_hash and episode_id==self.episode,'FOREIGN_ROUTE_OR_EPISODE'
  assert set(receipt)=={'schema','packet_acquisitions','packet','packet_sha256','before_monotonic','after_monotonic','scan'},'UNDECLARED_RECEIPT_FIELDS'
  packet=receipt['packet'];tick=packet['native_tick'];assert type(tick)is int and tick>=0 and tick%5==0 and tick>self.tick,'NATIVE_PROGRESS_ORDER'
  assert set(packet)=={'body','body_lateral','native_tick','sim_time','body_measured_at','sent_at','dynamic_discovered','steering','controller_memory','coupled_episode','steering_motion_active'},'UNDECLARED_PACKET_FIELDS'
  assert self.tick<0 or tick==self.tick+5,'MISSING_MEASURED_PROGRESS_SLOT'
  assert self.tick>=0 or receipt['packet_sha256']==self.origin_hash,'FOREIGN_ROUTE_ORIGIN'
  measured=self.verify(receipt,tick,packet['sim_time']);finite(measured['body'],5);body=measured['body'];yaw=body[2]
  finite([measured['body_lateral']],1)
  assert abs(body[3])<=.13 and abs(body[4])<=.16 and abs(measured['body_lateral'])<=.03,'MEASURED_MOTION_ENVELOPE'
  rear=[body[0]-.3*math.cos(yaw),body[1]-.3*math.sin(yaw),yaw]
  allowance=0. if self.tick<0 else (.13+.03+.3*.16)*(tick-self.tick)*.01
  if self.rear is not None:assert math.dist(rear[:2],self.rear[:2])<=allowance+1e-8,'MEASURED_POSE_JUMP'
  lower=self.arc;upper=min(self.lengths[-1],lower+allowance)
  candidates=[]
  for i in range(self.end):
   lo=max(lower,self.lengths[i]);hi=min(upper,self.lengths[i+1])
   if lo>hi+1e-12:continue
   a,b=self.path[i:i+2];dx=b[0]-a[0];dy=b[1]-a[1];edge=self.lengths[i+1]-self.lengths[i]
   t=((rear[0]-a[0])*dx+(rear[1]-a[1])*dy)/(edge*edge);s=max(lo,min(hi,self.lengths[i]+t*edge));p=self.pose(s)
   candidates.append((math.dist(rear[:2],p[:2]),s,p))
  assert candidates,'NO_BOUNDED_PROGRESS_EDGE';distance,s,p=min(candidates,key=lambda x:(x[0],x[1]))
  assert distance<=.04+1e-10 and abs(wrap(rear[2]-p[2]))<=.035+1e-10,'NOMINAL_TRACKING_REFUSAL'
  finish=min(self.lengths[-1],s+.6);window=[self.pose(s)]
  window += [self.path[i][:]for i in range(1,self.end+1)if s+1e-10<self.lengths[i]<finish-1e-10]
  if finish>s+1e-10:window.append(self.pose(finish))
  at_end=finish==s
  self.tick=tick;self.arc=s;self.rear=rear;self.poisoned=False
  return dict(native_tick=tick,origin_packet_sha256=receipt['packet_sha256'],episode_id=self.episode,full_route_sha256=self.route_hash,frontend_source_sha256=self.source_hash,progress_arc_m=s,segment_index=0,gear=self.gear,local_poses_xyyawgear=window,local_arc_length_m=finish-s,status='STOP_AT_CUSP_OR_END'if at_end else'MEASURED_LOCAL_WINDOW',gear_transition_authorized=False,physical_or_whole_goal_authorized=False,progress_is_measured_not_command_integrated=True)
