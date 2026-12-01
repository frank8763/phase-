"""Actual zero-native live-sensor qualification; no algorithm or optimizer."""
from pathlib import Path
R=Path(__file__).resolve().parents[2]
H=Path(__file__).resolve().parent
import sys
sys.path.insert(0,str(R))

def entry_body():
 from experiments.manual_four_lane.recording_qualification import change
 raw=(H/'qualify_initializer.py').read_text()
 seam="        instance=factory.create_vehicle(out/'physics',task)"
 added=seam+"\n        from experiments.manual_four_lane.preflight_four import capture_live\n        sensor_result=capture_live(c,guard,instance,np,task,files,quota,out,window,bound)"
 raw=change(raw,seam,added)
 old="if name!='search'or filename!=str(geometric)or not constructor_geometry(frame):"
 new="if not(name=='predict'and filename==str(R/'experiments/v2176_sccr_common_plant_component/union_sampler.py')and __import__('experiments.manual_four_lane.preflight_four',fromlist=['sensor_prediction']).sensor_prediction(frame))and (name!='search'or filename!=str(geometric)or not constructor_geometry(frame)):"
 raw=change(raw,old,new)

 raw=change(raw,'    install(method)',"    install(method)\n    from experiments.manual_four_lane.native_affinity import install as seal_affinity\n    seal_affinity()")
 raw=change(raw,'        guard.install(admission=initializer_admission);c.ACTIVE_EXEC_GUARD=guard',"        from experiments.manual_four_lane.production_source import install_timer\n        install_timer(c,guard,method)\n        guard.install(admission=initializer_admission);c.ACTIVE_EXEC_GUARD=guard")
 raw=change(raw,"result.update(passed=True,initializer_returned=True,source_qualified=False,", "result.update(passed=True,initializer_returned=True,source_qualified=False,live_sensor_qualification=sensor_result,")
 compile(raw,str(H/'qualify_initializer.py'),'exec',dont_inherit=True)
 return raw.encode()

def sensor_save(context, quota, out, owner_save):
 if context.CAPTURE_LAYOUT=='PHREC1_BATCH':
  access=context.BATCH_ACCESS
  if (owner_save is None or access is None or access.writer is None
      or access.output!=out or quota.output!=out):
   raise ValueError('LIVE_BATCH_SENSOR_REQUIRES_ACTIVE_OWNER_WRITER')
  return owner_save
 if owner_save is not None:return owner_save
 from experiments.v2271_joined_initializer_recording_driver.compact_json import atomic
 def save(name,value):
  return quota.atomic(out/name,value,atomic)
 return save

def capture_live(c,guard,v,np,task,source,quota,out,window,bound,*,receipt=None,save_request=False,owner_save=None):
 import time,os,threading,sys
 from experiments.v2334_four_lane_io.entry_support import verify
 from experiments.manual_four_lane.providers import Filter
 from experiments.manual_four_lane.audit_console import qualify_sensor_bytes
 from experiments.manual_four_lane.lifecycle import validate
 validate(np,sys.modules['mujoco'],guard)
 def admission(actual_task,*,purpose='normal'):
  verify(c.GLOBAL_LOCK_FDS)
  if (actual_task!=task or not task['initializer_qualification_only']or task['models_authorized_for_navigation']
      or time.time()>=window['absolute_deadline_unix']or os.sched_getaffinity(0)!={c.LANES[c.METHOD]}
      or not guard.active or guard.owner!=(os.getpid(),threading.get_ident())):
   raise ValueError('LIVE_SENSOR_ONLY_AUTHORITY')
  return dict(scope='ACTUAL_ZERO_NATIVE_SENSOR_QUALIFICATION',models_authorized=True,assignment=task),window,source
 previous_admission=c.admission
 save=sensor_save(c,quota,out,owner_save)
 c.admission=admission
 if c.METHOD=='SCCR':
  previous=c.load('actual_SCCR_initial_controller',R/'experiments/v2176_sccr_common_plant_component/cp_controller.py').Controller(task['run_id'])
 else:
  previous=Filter(method=c.METHOD,task=task,source=source,np=np,save=save,build_request=None,client_factory=None)
 sampler=None
 try:
  observation=c.load('actual_sensor_receipt',c.C/'observation.py')
  if receipt is None:
   scan=observation.scan_only(v.scan(),v.count,float(v.d.time))
   receipt=observation.acquire(v,bound,scan)
  sampler=c.load('actual_live_complete186_sampler',R/'experiments/v2176_sccr_common_plant_component/union_sampler.py').Sampler(v,np,save,quota,source,out,task,bound,previous)
  if c.METHOD=='SCCR':
   record=sampler.capture(receipt)
  else:
   previous.sampler=sampler;previous.bind_shared_sensor(sampler.capture)
   record=previous.capture_shared(receipt)
  proof=qualify_sensor_bytes(np,v,task,source,out,c.load,c.read,receipt,record)
  if save_request:
   save_initial_request(c,np,task,source,out,save,receipt,record)
  queries=previous.proposals if c.METHOD=='SCCR' else previous.queries
  if v.count!=0 or float(v.d.time)!=0.or queries:raise ValueError('SENSOR_QUALIFIER_STEPPED_OR_QUERIED')
  return dict(passed=True,full186_actual_producer=True,independent_sensor_bytes=proof,
   actual_native=0,algorithm_queries=0,formal48=0,renderer_frames=sampler.depth.frames,
   actor_counts=sampler.counts,complete_method_six_gates_qualified=False)
 finally:
  try:
   if c.METHOD=='SCCR' and sampler is not None:sampler.close()
  finally:
   try:previous.close()
   finally:c.admission=previous_admission

def save_initial_request(c,np,task,source,out,save,receipt,record):
 from experiments.manual_four_lane.assembly import shared_frame
 from experiments.manual_four_lane.method_artifacts import verify_shared_frame
 route=c.read(out/'SCCR_UNION_PUBLIC_ROUTE.json')
 path=np.asarray(route['original_virtual_rear_path'])
 before=sys.path[:];sys.path.insert(0,str(R/'experiments/v1370_overnight_controller_matrix'))
 try: segments=c.load('fixed_stop_registered_segments',R/'experiments/v1370_overnight_controller_matrix/segments.py').split(path)
 finally:sys.path[:]=before
 if not segments or receipt['packet']['native_tick']!=0:
  raise ValueError('UNIFIED_REQUEST_REQUIRES_MEASURED_START')
 selected=c.load('fixed_stop_nominal',c.C/'nominal.py').reanchor(receipt['packet'],segments[0])
 frame=c.load('fixed_stop_request',c.C/'current_request.py').build(np,receipt,None,selected,source,run_id=task['run_id'],causal=None)
 frame=shared_frame(frame,receipt,record,np,source)
 verify_shared_frame(frame,source)
 if c.METHOD=='PRIEST':
  from experiments.manual_dec01_remaining.priest_online import request
  from experiments.manual_dec01_remaining.priest_transport import selected_port
  frame=request(frame,selected,selected_port(source),source,sequence=0)
 save('FILTER_PLAN_00.json',dict(origin_native=0,body=receipt['packet']['body'],path=path.tolist(),segments=segments,validation=route['revalidation']))
 save('FILTER_QUERY_0000_ROUTE.json',dict(selected=selected,plan=0,segment=0))
 save('FILTER_QUERY_0000_INPUT.json',frame)

def sensor_prediction(frame):
 import context,types
 from experiments.manual_four_lane.sccr_source import bodies
 from experiments.v2264_derived_runtime_code_binding.code_identity import code_sha
 path=R/'experiments/v2176_sccr_common_plant_component/union_sampler.py'
 code=compile(bodies(context.METHOD)['union_sampler.py'],str(path),'exec',dont_inherit=True)
 pending=[code];found=[]
 while pending:
  c=pending.pop()
  if c.co_name=='predict':found.append(c)
  pending.extend(c for c in c.co_consts if isinstance(c,types.CodeType))
 if len(found)!=1 or code_sha(frame.f_code)!=code_sha(found[0]):return False
 sampler=frame.f_locals['self'];d=frame.f_locals['d']
 return (d in (107,186)and sampler.v.count==0 and sampler.task['initializer_qualification_only']
  and not sampler.task['models_authorized_for_navigation']and sampler.last==-1
  and sampler.source==context.ACTIVE_EXEC_GUARD.source)

if __name__=='__main__':
 exec(compile(entry_body(),str(H/'qualify_initializer.py'),'exec',dont_inherit=True),dict(__file__=str(H/'qualify_initializer.py'),__name__='__main__'))
