"""One source-hook/event check; stand-ins are explicit, no original imports."""
import ast,copy,hashlib,json,os,struct,time
from pathlib import Path
from frontier import ScanFrontier
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
class Bits:
 def __init__(self):self.raw=b'unchanged-state'
 def tobytes(self):return self.raw
class Data:
 def __init__(self):
  self.time=0.
  for k in ('qpos','qvel','ctrl','mocap_pos','mocap_quat'):setattr(self,k,Bits())
def packet(k):return dict(native_tick=k,time=.01*k,xy=[0.,0.],yaw=0.,ranges=[1.]*32,raw_lidar=[1.]*32)
class StandIn:
 def __init__(self,mode='normal'):
  self.count=0;self.d=Data();self.rows=[];self.commands=[];self.contacts=[[]];self.sensor_rows=[packet(0) for _ in range(3)];self.mode=mode;self.scan_calls=0
 def scan(self):
  self.scan_calls+=1
  if self.mode=='exception':raise RuntimeError('FIXED_STAND_IN_SENSOR_FAULT')
  p=packet(self.count)
  if self.mode=='bad_shape':p['ranges']=p['ranges'][:-1]
  if self.mode=='bad_float':p['yaw']=float('nan')
  self.sensor_rows.append(p)
  if self.mode=='extra_append':self.sensor_rows.append(copy.deepcopy(p))
  if self.mode=='state_mutation':self.d.ctrl.raw=b'mutated'
  return dict(p,yaw=1.) if self.mode=='return_mismatch' else p
 def advance(self,k):self.count=k;self.d.time=.01*k

def main():
 assert os.sched_getaffinity(0)=={0};start=time.monotonic()
 parent=R/'experiments/v2266_driver_exec_guard_join/driver_binding.py';new=C/'driver_binding.py'
 old=parent.read_text();source=new.read_text();erased=source
 edits=[('from experiments.v2269_scan_frontier_join.frontier import ScanFrontier\n',''),('        self.scan_frontier=ScanFrontier(self.vehicle)\n',''),('        self.scan_frontier.healthy()\n',''),('        if hasattr(self,"scan_frontier"):self.scan_frontier.close()\n','')]
 for a,b in edits:assert erased.count(a)==1;erased=erased.replace(a,b)
 assert ast.dump(ast.parse(erased),include_attributes=False)==ast.dump(ast.parse(old),include_attributes=False)
 compile(source,str(new),'exec')
 v=StandIn();before=copy.deepcopy(v.sensor_rows);g=ScanFrontier(v)
 assert g.adopted==3 and v.scan_calls==0 and v.sensor_rows==before
 for k in [0,5,10,15]:v.advance(k);answer=v.scan();assert answer is v.sensor_rows[-1];g.healthy()
 assert g.accepted==4 and len(v.sensor_rows)==7 and v.scan_calls==4
 g.close();assert g.closed
 negatives=[]
 def refusal(label,operation):
  try:operation()
  except (AssertionError,ValueError,RuntimeError):negatives.append(label)
  else:raise AssertionError('NEGATIVE_ACCEPTED:'+label)
 refusal('post_close_scan',v.scan);refusal('post_close_native_guard',g.healthy)
 for mode in ['return_mismatch','extra_append','state_mutation','bad_shape','bad_float','exception']:
  w=StandIn(mode);h=ScanFrontier(w);refusal(mode,w.scan);assert h.poisoned and not h.active
  refusal(mode+'_blocks_future_native',h.healthy)
 for label,ticks in [('duplicate',[0,0]),('backward',[5,0]),('nonmultiple',[1])]:
  w=StandIn();h=ScanFrontier(w)
  for k in ticks[:-1]:w.advance(k);w.scan()
  w.advance(ticks[-1]);calls=w.scan_calls;refusal(label,w.scan);assert w.scan_calls==calls and h.poisoned
 w=StandIn();h=ScanFrontier(w);w.sensor_rows.append(packet(0));refusal('unaccounted_append',h.healthy)
 witnesses=[]
 for p in [parent,C/'driver_binding.py',C/'frontier.py',R/'experiments/v2266_driver_exec_guard_join/capture_join.py',R/'experiments/v2255_combined_prefix_reservation/combined.py',R/'experiments/v945_rpccr_observation_liveness/physical.py',R/'experiments/v2266_driver_exec_guard_join/navigation.py',R/'experiments/v1691_dwa_receding_navigation/error_stop.py',R/'experiments/v2268_source_bound_record_schema/schema.py']:
  raw=p.read_bytes();witnesses.append(dict(path=str(p.relative_to(R)),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
 print(json.dumps(dict(scope='SCAN_FRONTIER_ACTUAL_DRIVER_SOURCE_JOIN_SOFTWARE_STAND_INS_ONLY',source_hook_erasure_AST_exact=True,stand_in_constructor_rows_adopted=3,adoption_callbacks=0,stand_in_live_ticks=[0,5,10,15],stand_in_live_scan_calls=4,negative=negatives,source_witnesses=witnesses,no_original_scan_or_saved_readout_rerun=True,no_original_driver_or_capture_or_combined_methods_executed=True,guard_installed_in_original_owner=False,prospective_accepted_events_only=True,total_floor_n5_plus2_still_not_claimed=True,complete_future_capacity_or_physical_Source_qualified=False,source_model_numeric_native_renderer_actor_replay_audit=0,formal48_executed=0,wall_s=time.monotonic()-start),separators=(',',':')))
if __name__=='__main__':main()
